import asyncio
from collections.abc import AsyncGenerator
from contextlib import AsyncExitStack, asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo import AsyncMongoClient
from sqlalchemy.exc import OperationalError
from starlette.routing import Route

from homepedia_api.db import create_database_engine
from homepedia_api.errors import PROBLEM_RESPONSE, register_error_handlers
from homepedia_api.mcp.auth import MCPSettings
from homepedia_api.repositories.collection_queue import make_queue
from homepedia_api.routes import (
    admin_collection,
    exports,
    health,
    public,
    saved_selections,
    territories,
    themes,
    urban_planning,
)
from homepedia_api.routes.admin_collection import QueueAccess
from homepedia_api.settings import get_settings


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    engine = create_database_engine(settings.sqlalchemy_url)
    app.state.engine = engine
    try:
        if settings.environment == "local":
            try:
                async with asyncio.timeout(3), engine.connect():
                    pass
            except (OperationalError, TimeoutError):
                raise RuntimeError(
                    "Cannot connect to PostgreSQL: the API cannot start. "
                    "Check that Docker is running, then run `bun run db:start` "
                    "from the repository root and restart the API. "
                    "If you use another database, check DATABASE_URL in apps/api/.env."
                ) from None
        async with AsyncExitStack() as stack:
            queue, connector = make_queue(str(settings.database_url.get_secret_value()))
            await stack.enter_async_context(queue.open_async())
            app.state.collection_queue = QueueAccess(queue, connector)
            app.state.collection_mongo = None
            if settings.mongodb_uri:
                mongo: AsyncMongoClient = AsyncMongoClient(
                    settings.mongodb_uri.get_secret_value(), timeoutMS=3_000, tz_aware=True
                )
                stack.push_async_callback(mongo.close)
                app.state.collection_mongo = mongo
            if (mcp := getattr(app.state, "mcp", None)) is not None:
                await stack.enter_async_context(mcp.session_manager.run())
            yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    """Build the app without reading the configuration: the OpenAPI export stays offline."""
    app = FastAPI(
        title="Homepedia API",
        version="0.1.0",
        description="Territorial real estate exploration.",
        lifespan=_lifespan,
        responses={500: PROBLEM_RESPONSE},
    )
    register_error_handlers(app)
    app.include_router(admin_collection.router)
    app.include_router(exports.router)
    app.include_router(health.router)
    app.include_router(territories.router)
    app.include_router(public.router)
    app.include_router(themes.router)
    app.include_router(saved_selections.router)
    app.include_router(urban_planning.router)
    return app


def create_configured_app() -> FastAPI:
    app = create_app()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_allowed_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    mcp_settings = MCPSettings()
    if mcp_settings.resource_url:
        from homepedia_api.mcp.server import create_server, transport_security

        mcp = create_server(lambda: app.state.engine, mcp_settings)
        transport = mcp.streamable_http_app(
            stateless_http=True,
            json_response=True,
            transport_security=transport_security(mcp_settings),
        )
        app.router.routes.extend(
            [
                Route("/mcp", endpoint=transport),
                Route("/.well-known/oauth-protected-resource/mcp", endpoint=transport),
            ]
        )
        app.state.mcp = mcp
    return app
