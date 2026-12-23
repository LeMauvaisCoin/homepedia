from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.pagination import Pagination
from homepedia_api.public_models import (
    Catalogue,
    CatalogueTheme,
    Comparison,
    ComparisonRow,
    ComparisonSelection,
    DatasetVersion,
    DwellingType,
    IndicatorDefinition,
    IndicatorFilters,
    IndicatorPage,
    SalesObservation,
    SalesPublication,
    SaleType,
    Territory,
    TerritoryFilters,
    TerritoryPage,
)
from homepedia_api.repositories import sales, territories
from homepedia_api.repositories.themes import SALES_LIMITS, SALES_METHOD
from homepedia_api.services import themes as themes_service

_SALES_METHOD = SALES_METHOD
_SALES_LIMITS = SALES_LIMITS


class UnknownCommunesError(ValueError):
    """The requested codes are missing in the current geography."""


async def list_territories(
    connection: AsyncConnection, filters: TerritoryFilters, pagination: Pagination
) -> TerritoryPage:
    rows, total = await territories.list_territories(connection, filters, pagination)
    return TerritoryPage(
        items=[Territory.model_validate(row) for row in rows],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )


async def get_catalogue(connection: AsyncConnection, *, theme: str | None = None) -> Catalogue:
    if theme is None:
        theme_list = await themes_service.list_themes(connection)
        sales_theme = next((item for item in theme_list.items if item.theme == "sales"), None)
        sales_publication = (
            SalesPublication.model_validate(sales_theme.publication.model_dump())
            if sales_theme is not None and sales_theme.publication is not None
            else None
        )
        all_indicators = sorted(
            (indicator for item in theme_list.items for indicator in item.indicators),
            key=lambda indicator: (indicator.theme, indicator.code),
        )
        compact_themes = [
            CatalogueTheme(
                theme=item.theme,
                label=item.label,
                category=item.category,
                levels=item.levels,
                dimensions=item.dimensions,
                publication=item.publication,
                indicator_codes=[indicator.code for indicator in item.indicators],
                method=item.method,
                limits=item.limits,
            )
            for item in theme_list.items
        ]
        return Catalogue(
            indicators=all_indicators,
            sales_publication=sales_publication,
            method=_SALES_METHOD,
            limits=_SALES_LIMITS,
            themes=compact_themes,
        )

    publication = await sales.get_publication(connection)
    sales_publication = None
    if publication is not None:
        publication_id = publication["id"]
        geography_version = publication["geography_version"]
        sales_publication = SalesPublication(
            id=str(publication_id),
            geography_version=geography_version,
            published_at=publication["published_at"],
            years=await sales.get_years(connection, publication_id, geography_version),
            datasets=[
                DatasetVersion.model_validate(row)
                for row in await sales.get_datasets(connection, publication_id)
            ],
        )
    return Catalogue(
        indicators=[
            IndicatorDefinition.model_validate(row)
            for row in await sales.get_definitions(connection, theme)
        ],
        sales_publication=sales_publication,
        method=_SALES_METHOD,
        limits=_SALES_LIMITS,
    )


async def list_indicators(
    connection: AsyncConnection, filters: IndicatorFilters, pagination: Pagination
) -> IndicatorPage:
    catalogue = await get_catalogue(connection, theme="sales")
    publication = catalogue.sales_publication
    items: list[SalesObservation] = []
    total = 0
    if publication is not None:
        rows, total = await sales.list_observations(
            connection,
            filters,
            int(publication.id),
            publication.geography_version,
            pagination.limit,
            pagination.offset,
        )
        items = [SalesObservation.model_validate(row) for row in rows]
    return IndicatorPage(
        items=items,
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
        publication=publication,
        indicators=catalogue.indicators,
        method=catalogue.method,
        limits=catalogue.limits,
    )


async def sales_for_communes(
    connection: AsyncConnection,
    publication: SalesPublication | None,
    codes: list[str],
    year: int | None,
    dwelling_type: DwellingType,
    sale_type: SaleType,
) -> dict[str, SalesObservation]:
    if publication is None or year is None or not codes:
        return {}

    filters = IndicatorFilters(
        level="commune",
        year=year,
        dwelling_type=dwelling_type,
        sale_type=sale_type,
    )
    rows = await sales.observations_for_codes(
        connection,
        filters,
        int(publication.id),
        publication.geography_version,
        codes,
    )
    return {row["code"]: SalesObservation.model_validate(row) for row in rows}


async def compare_communes(
    connection: AsyncConnection, selection: ComparisonSelection
) -> Comparison:
    communes = {
        row["code"]: Territory.model_validate(row)
        for row in await territories.get_territories(connection, "commune", selection.codes)
    }
    missing_codes = [code for code in selection.codes if code not in communes]
    if missing_codes:
        raise UnknownCommunesError(f"Unknown commune codes: {', '.join(missing_codes)}.")

    catalogue = await get_catalogue(connection, theme="sales")
    publication = catalogue.sales_publication
    year = selection.year
    if year is None and publication and publication.years:
        year = publication.years[0]

    observations = await sales_for_communes(
        connection,
        publication,
        selection.codes,
        year,
        selection.dwelling_type,
        selection.sale_type,
    )

    items = []
    for code in selection.codes:
        observation = observations.get(code)
        if observation is None:
            status = "missing"
        elif observation.q25_price_m2 is None:
            status = "low_count"
        else:
            status = "available"
        items.append(
            ComparisonRow(territory=communes[code], observation=observation, status=status)
        )
    return Comparison(
        items=items,
        year=year,
        dwelling_type=selection.dwelling_type,
        sale_type=selection.sale_type,
        publication=publication,
        indicators=catalogue.indicators,
        method=catalogue.method,
        limits=catalogue.limits,
    )
