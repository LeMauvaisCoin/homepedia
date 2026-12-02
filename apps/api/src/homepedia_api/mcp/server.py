from collections.abc import Callable
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, Field
from sqlalchemy.ext.asyncio import AsyncEngine

from homepedia_api.mcp.auth import JWTVerifier, MCPSettings
from homepedia_api.pagination import Pagination
from homepedia_api.public_models import (
    Catalogue,
    Comparison,
    ComparisonSelection,
    IndicatorFilters,
    IndicatorPage,
    TerritoryFilters,
    TerritoryPage,
)
from homepedia_api.services import public

READ_SCOPE = "mcp:read"


def create_server(
    engine: Callable[[], AsyncEngine], settings: MCPSettings | None = None
) -> MCPServer:
    verifier = None
    auth = None
    if settings and settings.resource_url and settings.issuer_url and settings.jwks_url:
        verifier = JWTVerifier(
            issuer=settings.issuer_url,
            resource=str(settings.resource_url),
            jwks_url=str(settings.jwks_url),
        )
        auth = AuthSettings(
            issuer_url=AnyHttpUrl(settings.issuer_url),
            resource_server_url=settings.resource_url,
            required_scopes=[READ_SCOPE],
            validate_token_resource=True,
        )
    server = MCPServer("Homepedia", token_verifier=verifier, auth=auth)

    read_only = ToolAnnotations(read_only_hint=True, destructive_hint=False, open_world_hint=False)

    @server.tool(annotations=read_only)
    async def get_catalogue() -> Catalogue:
        """List indicator definitions, sources, current publication coverage, methods and limits."""
        async with engine().connect() as connection:
            return await public.get_catalogue(connection)

    @server.tool(annotations=read_only)
    async def list_territories(
        filters: TerritoryFilters | None = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> TerritoryPage:
        """Search territories by name or code, with filters and pagination."""
        async with engine().connect() as connection:
            return await public.list_territories(
                connection, filters or TerritoryFilters(), Pagination(limit, offset)
            )

    @server.tool(annotations=read_only)
    async def list_indicators(
        filters: IndicatorFilters | None = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> IndicatorPage:
        """Read published sales indicators with provenance, filters and pagination."""
        async with engine().connect() as connection:
            return await public.list_indicators(
                connection, filters or IndicatorFilters(), Pagination(limit, offset)
            )

    @server.tool(annotations=read_only)
    async def compare_communes(selection: ComparisonSelection) -> Comparison:
        """Compare two to four distinct commune codes on the same sales dimensions."""
        async with engine().connect() as connection:
            try:
                return await public.compare_communes(connection, selection)
            except public.UnknownCommunesError as error:
                raise ToolError(str(error)) from error

    @server.resource(
        "homepedia://catalogue/sales",
        name="Sales catalogue",
        description="Published sales definitions, methods, coverage, provenance and limits.",
        mime_type="application/json",
    )
    async def sales_catalogue() -> str:
        return (await get_catalogue()).model_dump_json()

    return server


def transport_security(settings: MCPSettings) -> TransportSecuritySettings:
    resource = settings.resource_url
    if resource is None or resource.host is None:
        raise ValueError("MCP_RESOURCE_URL is required.")
    host = resource.host
    return TransportSecuritySettings(
        allowed_hosts=[host, f"{host}:{resource.port}"] if resource.port else [host],
        allowed_origins=[],
    )
