from dataclasses import dataclass
from typing import Annotated

from clerk_backend_api.security import (
    AuthenticateRequestOptions,
)
from clerk_backend_api.security import authenticate_request_async as authenticate_clerk_request
from fastapi import Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from homepedia_api.settings import get_settings

_bearer = HTTPBearer(
    scheme_name="ClerkSession",
    bearerFormat="JWT",
    description="Clerk session token.",
    auto_error=False,
)


@dataclass(frozen=True, slots=True)
class Principal:
    subject: str
    is_admin: bool


@dataclass(frozen=True, slots=True)
class _BearerRequest:
    headers: dict[str, str]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail="A valid session is required",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(_bearer)],
) -> Principal:
    if credentials is None:
        raise _unauthorized()

    settings = get_settings()
    if not (settings.clerk_jwt_key and settings.clerk_issuer and settings.clerk_authorized_parties):
        raise _unauthorized()

    state = await authenticate_clerk_request(
        _BearerRequest(headers={"Authorization": f"Bearer {credentials.credentials}"}),
        AuthenticateRequestOptions(
            jwt_key=settings.clerk_jwt_key,
            authorized_parties=settings.clerk_authorized_parties,
            accepts_token=["session_token"],
        ),
    )
    if not state.is_authenticated or state.payload is None:
        raise _unauthorized()

    claims = state.payload
    subject = claims.get("sub")
    session = claims.get("sid")
    if (
        claims.get("iss") != settings.clerk_issuer
        or claims.get("exp") is None
        or claims.get("sts", "active") != "active"
        or not isinstance(subject, str)
        or not subject.startswith("user_")
        or not isinstance(session, str)
        or not session.startswith("sess_")
    ):
        raise _unauthorized()

    return Principal(subject=subject, is_admin=claims.get("homepedia_role") == "admin")


async def authenticate_request(request: Request) -> Principal:
    """Verify a bearer session outside of FastAPI route dependencies."""
    return await get_current_user(await _bearer(request))


CurrentUserDep = Annotated[Principal, Depends(get_current_user)]


async def require_admin(principal: CurrentUserDep) -> Principal:
    if not principal.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access is required")
    return principal


AdminDep = Annotated[Principal, Depends(require_admin)]
