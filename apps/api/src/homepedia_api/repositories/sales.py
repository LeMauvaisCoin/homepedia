from collections.abc import Sequence

from sqlalchemy import RowMapping, Select, func, select
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.public_models import IndicatorFilters
from homepedia_api.repositories.territories import CURRENT_VINTAGE
from homepedia_api.tables import t_datasets as datasets
from homepedia_api.tables import t_indicators as indicators
from homepedia_api.tables import t_publication_datasets as publication_datasets
from homepedia_api.tables import t_publications as publications
from homepedia_api.tables import t_sales_indicators as sales
from homepedia_api.tables import t_sources as sources

_OBSERVATION_COLUMNS = (
    sales.c.code,
    sales.c.level,
    sales.c.year,
    sales.c.dwelling_type,
    sales.c.sale_type,
    sales.c.sales_count,
    sales.c.median_price_m2,
    sales.c.q25_price_m2,
    sales.c.q75_price_m2,
    sales.c.median_price,
    sales.c.median_surface,
)
_SALES_SORTS = {
    "year": sales.c.year,
    "code": sales.c.code,
    "sales_count": sales.c.sales_count,
    "median_price_m2": sales.c.median_price_m2,
}


async def get_publication(connection: AsyncConnection) -> RowMapping | None:
    statement = select(
        publications.c.id, publications.c.geography_version, publications.c.published_at
    ).where(
        publications.c.scope == "sales",
        publications.c.status == "published",
        publications.c.geography_version == CURRENT_VINTAGE,
    )
    return (await connection.execute(statement)).mappings().one_or_none()


async def get_datasets(connection: AsyncConnection, publication_id: int) -> Sequence[RowMapping]:
    statement = (
        select(datasets.c.source_code, datasets.c.version, datasets.c.collected_at)
        .join(publication_datasets, publication_datasets.c.dataset_id == datasets.c.id)
        .where(publication_datasets.c.publication_id == publication_id)
        .order_by(datasets.c.source_code, datasets.c.version)
    )
    return (await connection.execute(statement)).mappings().all()


async def get_years(
    connection: AsyncConnection, publication_id: int, geography_version: str
) -> list[int]:
    statement = (
        select(sales.c.year)
        .where(
            sales.c.publication_id == publication_id, sales.c.geography_version == geography_version
        )
        .distinct()
        .order_by(sales.c.year.desc())
    )
    return list((await connection.scalars(statement)).all())


async def get_definitions(connection: AsyncConnection, theme: str | None) -> Sequence[RowMapping]:
    statement = (
        select(
            indicators.c.theme,
            indicators.c.code,
            indicators.c.label,
            indicators.c.unit,
            indicators.c.definition,
            func.jsonb_build_object(
                "code",
                sources.c.code,
                "name",
                sources.c.name,
                "publisher",
                sources.c.publisher,
                "license",
                sources.c.license,
                "homepage_url",
                sources.c.homepage_url,
            ).label("source"),
        )
        .join(sources, sources.c.code == indicators.c.source_code)
        .order_by(indicators.c.theme, indicators.c.code)
    )
    if theme is not None:
        statement = statement.where(indicators.c.theme == theme)
    return (await connection.execute(statement)).mappings().all()


def observation_selection(
    filters: IndicatorFilters, publication_id: int, geography_version: str
) -> Select:
    """Filter a single publication before any sort, count or page."""
    selection = select(*_OBSERVATION_COLUMNS).where(
        sales.c.publication_id == publication_id,
        sales.c.geography_version == geography_version,
    )
    for column, value in (
        (sales.c.level, filters.level),
        (sales.c.code, filters.code),
        (sales.c.year, filters.year),
        (sales.c.dwelling_type, filters.dwelling_type),
        (sales.c.sale_type, filters.sale_type),
    ):
        if value is not None:
            selection = selection.where(column == value)
    if filters.codes:
        selection = selection.where(sales.c.code.in_(filters.codes))
    return selection


async def list_observations(
    connection: AsyncConnection,
    filters: IndicatorFilters,
    publication_id: int,
    geography_version: str,
    limit: int,
    offset: int,
) -> tuple[Sequence[RowMapping], int]:
    selection = observation_selection(filters, publication_id, geography_version)
    sort = _SALES_SORTS[filters.sort]
    sort = sort.asc() if filters.order == "asc" else sort.desc()
    page = (
        selection.order_by(
            sort.nulls_last(),
            sales.c.level,
            sales.c.code,
            sales.c.year,
            sales.c.dwelling_type,
            sales.c.sale_type,
        )
        .limit(limit)
        .offset(offset)
    )
    total = select(func.count()).select_from(selection.subquery())
    rows = (await connection.execute(page)).mappings().all()
    return rows, (await connection.execute(total)).scalar_one()


async def observations_for_codes(
    connection: AsyncConnection,
    filters: IndicatorFilters,
    publication_id: int,
    geography_version: str,
    codes: list[str],
) -> Sequence[RowMapping]:
    statement = observation_selection(filters, publication_id, geography_version).where(
        sales.c.code.in_(codes)
    )
    return (await connection.execute(statement)).mappings().all()
