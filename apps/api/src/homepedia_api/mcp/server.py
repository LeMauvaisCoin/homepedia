from collections.abc import Callable
from typing import Annotated

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncEngine

from homepedia_api.errors import QueryValidationError
from homepedia_api.mcp.auth import JWTVerifier, MCPSettings
from homepedia_api.pagination import MAX_EXPLORER_PAGE_SIZE, Pagination
from homepedia_api.public_models import (
    Catalogue,
    Comparison,
    ComparisonSelection,
    IndicatorFilters,
    IndicatorPage,
    ObservationYear,
    TerritoryCode,
    TerritoryFilters,
    TerritoryLevel,
    TerritoryPage,
    ThemeCategory,
    ThemeCode,
)
from homepedia_api.services import public
from homepedia_api.services import themes as themes_service
from homepedia_api.services import urban_planning as urban_planning_service
from homepedia_api.theme_models import (
    TerritoryProfile,
    TerritoryProfileQuery,
    ThemeComparison,
    ThemeComparisonSelection,
    ThemeIndicatorFilters,
    ThemeIndicatorPage,
    ThemeList,
)
from homepedia_api.urban_planning_models import (
    CommuneCode,
    UrbanZonePage,
    UrbanZoneQuery,
    UrbanZoneType,
)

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
        limit: Annotated[int, Field(ge=1, le=MAX_EXPLORER_PAGE_SIZE)] = 20,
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

    @server.tool(annotations=read_only)
    async def list_themes(category: ThemeCategory | None = None) -> ThemeList:
        """List all published indicator themes, their sources, methods, limits and publications."""
        async with engine().connect() as connection:
            return await themes_service.list_themes(connection, category=category)

    @server.tool(annotations=read_only)
    async def list_theme_indicators(
        theme: ThemeCode,
        filters: ThemeIndicatorFilters | None = None,
        limit: Annotated[int, Field(ge=1, le=MAX_EXPLORER_PAGE_SIZE)] = 20,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> ThemeIndicatorPage:
        """Read published indicators for any theme with provenance, filters and pagination."""
        async with engine().connect() as connection:
            try:
                return await themes_service.list_theme_indicators(
                    connection,
                    theme,
                    filters or ThemeIndicatorFilters(),
                    Pagination(limit, offset),
                )
            except QueryValidationError as error:
                raise ToolError(error.message) from error

    @server.tool(annotations=read_only)
    async def compare_theme_territories(
        theme: ThemeCode, selection: ThemeComparisonSelection
    ) -> ThemeComparison:
        """Compare two to four distinct territories at one level on a published theme."""
        async with engine().connect() as connection:
            try:
                return await themes_service.compare_theme_territories(connection, theme, selection)
            except (themes_service.UnknownTerritoryError, QueryValidationError) as error:
                raise ToolError(str(error)) from error

    @server.tool(annotations=read_only)
    async def get_territory_profile(
        level: TerritoryLevel,
        code: TerritoryCode,
        themes: Annotated[list[ThemeCode] | None, Field(max_length=29)] = None,
        year: ObservationYear | None = None,
    ) -> TerritoryProfile:
        """Get the multi-theme indicator profile for a single territory."""
        try:
            query = TerritoryProfileQuery(themes=themes, year=year)
        except ValidationError as error:
            raise ToolError(str(error)) from error
        async with engine().connect() as connection:
            try:
                return await themes_service.get_territory_profile(connection, level, code, query)
            except themes_service.UnknownTerritoryError as error:
                raise ToolError(str(error)) from error

    @server.tool(annotations=read_only)
    async def list_urban_planning_zones(
        commune: CommuneCode,
        zone_type: UrbanZoneType | None = None,
        label: Annotated[str | None, Field(min_length=1, max_length=40)] = None,
        include_geometry: bool = False,
        simplify_tolerance: Annotated[float, Field(ge=0.0, le=0.01)] = 0.0001,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
        offset: Annotated[int, Field(ge=0)] = 0,
    ) -> UrbanZonePage:
        """List published PostGIS urban planning zones and zone summaries for a commune."""
        try:
            query = UrbanZoneQuery(
                commune=commune,
                zone_type=zone_type,
                label=label,
                include_geometry=include_geometry,
                simplify_tolerance=simplify_tolerance,
                limit=limit,
                offset=offset,
            )
        except ValidationError as error:
            raise ToolError(str(error)) from error
        async with engine().connect() as connection:
            return await urban_planning_service.list_urban_zones(
                connection, query, query.pagination
            )

    @server.resource(
        "homepedia://catalogue/sales",
        name="Sales catalogue",
        description="Published sales definitions, methods, coverage, provenance and limits.",
        mime_type="application/json",
    )
    async def sales_catalogue() -> str:
        return (await get_catalogue()).model_dump_json()

    @server.resource(
        "homepedia://catalogue/themes",
        name="Themes catalogue",
        description="All 29 published indicator themes, their definitions, methods and coverage.",
        mime_type="application/json",
    )
    async def themes_catalogue() -> str:
        return (await list_themes()).model_dump_json()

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
