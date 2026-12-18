from collections.abc import Sequence

from sqlalchemy import RowMapping, Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.db import postgis
from homepedia_api.pagination import Pagination
from homepedia_api.public_models import TerritoryFilters, TerritoryLevel
from homepedia_api.tables import t_geography_versions as geography_versions
from homepedia_api.tables import t_territories as territories
from homepedia_api.tables import t_territory_code_aliases as aliases

CURRENT_VINTAGE = (
    select(geography_versions.c.code).where(geography_versions.c.is_current).scalar_subquery()
)

_TERRITORY_SORTS = {
    "name": territories.c.name,
    "code": territories.c.code,
    "population": territories.c.population,
}


def territory_selection(filters: TerritoryFilters) -> Select:
    """Filtered selection shared by paged and unpaginated reads."""
    selection = select(
        territories.c.code,
        territories.c.level,
        territories.c.name,
        territories.c.department_code,
        territories.c.region_code,
        territories.c.population,
        territories.c.geography_version,
        postgis.st_x(territories.c.centroid).label("longitude"),
        postgis.st_y(territories.c.centroid).label("latitude"),
    ).where(territories.c.geography_version == CURRENT_VINTAGE)
    if filters.level is not None:
        selection = selection.where(territories.c.level == filters.level)
    if filters.department_code is not None:
        selection = selection.where(territories.c.department_code == filters.department_code)
    if filters.region_code is not None:
        selection = selection.where(territories.c.region_code == filters.region_code)
    if filters.q is not None:
        alias = (
            select(aliases.c.alias_code)
            .where(
                aliases.c.geography_version == territories.c.geography_version,
                aliases.c.territory_level == territories.c.level,
                aliases.c.territory_code == territories.c.code,
                aliases.c.alias_code == filters.q.upper(),
            )
            .exists()
        )
        selection = selection.where(
            or_(
                territories.c.name.icontains(filters.q, autoescape=True),
                territories.c.code.istartswith(filters.q, autoescape=True),
                alias,
            )
        )
    return selection


async def list_territories(
    connection: AsyncConnection, filters: TerritoryFilters, pagination: Pagination
) -> tuple[Sequence[RowMapping], int]:
    selection = territory_selection(filters)
    sort = _TERRITORY_SORTS[filters.sort]
    sort = sort.asc() if filters.order == "asc" else sort.desc()
    page = (
        selection.order_by(sort.nulls_last(), territories.c.level, territories.c.code)
        .limit(pagination.limit)
        .offset(pagination.offset)
    )
    total = select(func.count()).select_from(selection.subquery())
    rows = (await connection.execute(page)).mappings().all()
    return rows, (await connection.execute(total)).scalar_one()


async def get_communes(connection: AsyncConnection, codes: list[str]) -> Sequence[RowMapping]:
    query = territory_selection(TerritoryFilters(level="commune")).where(
        territories.c.code.in_(codes)
    )
    return (await connection.execute(query)).mappings().all()


async def get_territory(
    connection: AsyncConnection, level: TerritoryLevel, code: str
) -> RowMapping | None:
    query = territory_selection(TerritoryFilters(level=level)).where(territories.c.code == code)
    return (await connection.execute(query)).mappings().one_or_none()
