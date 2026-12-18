import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

PROBLEM_MEDIA_TYPE = "application/problem+json"

logger = logging.getLogger(__name__)


class InvalidParameter(BaseModel):
    location: str = Field(
        description="Location of the invalid parameter.", examples=["query.limit"]
    )
    message: str = Field(examples=["Input should be less than or equal to 100"])


class Problem(BaseModel):
    """Structured error, in the RFC 9457 format."""

    type: str = Field(default="about:blank", description="Identifier of the error type.")
    title: str = Field(examples=["Invalid parameters"])
    status: int = Field(examples=[422])
    detail: str | None = None
    errors: list[InvalidParameter] = Field(default_factory=list)


PROBLEM_RESPONSE: dict[str, Any] = {"model": Problem, "content": {PROBLEM_MEDIA_TYPE: {}}}


class QueryValidationError(ValueError):
    """Structured domain validation error for query parameters."""

    def __init__(self, location: str, message: str) -> None:
        super().__init__(message)
        self.location = location
        self.message = message


def _problem_response(problem: Problem, headers: Mapping[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        problem.model_dump(),
        status_code=problem.status,
        media_type=PROBLEM_MEDIA_TYPE,
        headers=headers,
    )


async def _validation_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, RequestValidationError):
        raise exc
    errors = [
        InvalidParameter(
            location=".".join(str(part) for part in error["loc"]), message=error["msg"]
        )
        for error in exc.errors()
    ]
    return _problem_response(Problem(title="Invalid parameters", status=422, errors=errors))


async def _http_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, HTTPException):
        raise exc
    return _problem_response(Problem(title=exc.detail, status=exc.status_code), exc.headers)


async def _database_unavailable_handler(_request: Request, exc: Exception) -> JSONResponse:
    # The driver message names the host and port: it goes to the logs, not to the response.
    logger.error("Database unreachable: %s", exc)
    return _problem_response(
        Problem(
            title="Service unavailable",
            status=503,
            detail="The database is unreachable. Try again in a moment.",
        )
    )


class UnhandledErrorMiddleware:
    """Answer 500 in the contract format when an exception has no handler.

    A regular `Exception` handler would answer from `ServerErrorMiddleware`, outside the
    CORS middleware: the browser would hide the response from the frontend.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        response_started = False

        async def send_and_track(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, receive, send_and_track)
        except Exception:
            if response_started:
                raise
            logger.exception("Unexpected error on %s %s", scope["method"], scope["path"])
            response = _problem_response(Problem(title="Internal error", status=500))
            await response(scope, receive, send)


async def _query_validation_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, QueryValidationError):
        raise exc
    return _problem_response(
        Problem(
            title="Invalid parameters",
            status=422,
            errors=[InvalidParameter(location=exc.location, message=exc.message)],
        )
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(QueryValidationError, _query_validation_handler)
    app.add_exception_handler(HTTPException, _http_handler)
    app.add_exception_handler(OperationalError, _database_unavailable_handler)
    app.add_exception_handler(PoolTimeoutError, _database_unavailable_handler)
    app.add_middleware(UnhandledErrorMiddleware)
