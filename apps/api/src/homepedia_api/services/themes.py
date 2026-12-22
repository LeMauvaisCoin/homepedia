from collections import OrderedDict
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import Literal, cast

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.errors import QueryValidationError
from homepedia_api.pagination import Pagination
from homepedia_api.public_models import (
    DatasetVersion,
    DwellingType,
    IndicatorDefinition,
    SaleType,
    Territory,
    TerritoryLevel,
)
from homepedia_api.repositories import territories
from homepedia_api.repositories import themes as themes_repo
from homepedia_api.repositories.themes import THEME_REGISTRY, THEME_SPECS, ThemeSpec
from homepedia_api.theme_models import (
    IndicatorValue,
    RentSegment,
    TerritoryProfile,
    TerritoryProfileQuery,
    TerritoryThemeEntry,
    ThemeCategory,
    ThemeCode,
    ThemeComparison,
    ThemeComparisonRow,
    ThemeComparisonSelection,
    ThemeIndicatorFilters,
    ThemeIndicatorPage,
    ThemeList,
    ThemeObservation,
    ThemePublication,
    ThemeSummary,
)

# Published releases are immutable once promoted: cache distinct years per release to avoid
# rescanning the 29 indicator tables on every catalogue, themes or profile request.
_YEARS_CACHE_MAX_SIZE = 512
_YearsCacheKey = tuple[ThemeCode, int, str, datetime]
_years_cache: OrderedDict[_YearsCacheKey, list[int]] = OrderedDict()


class UnknownTerritoryError(ValueError):
    """The requested territory does not exist in the current geography."""


def clear_years_cache() -> None:
    """Clear the in-memory publication years cache (for tests)."""
    _years_cache.clear()


def _serialize_value(value: object) -> IndicatorValue:
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, Decimal):
        return float(value)
    return str(value)


def _to_observation(spec: ThemeSpec, row: RowMapping) -> ThemeObservation:
    dimensions = {dim: str(row[dim]) for dim in spec.dimensions}
    values = {col: _serialize_value(row[col]) for col in spec.value_columns}
    return ThemeObservation(
        code=str(row["code"]),
        level=cast(TerritoryLevel, row["level"]),
        year=int(cast(int, row["year"])),
        dimensions=dimensions,
        values=values,
    )


def _to_batch_observation(spec: ThemeSpec, row: RowMapping) -> ThemeObservation:
    raw_dimensions = cast(dict[str, object], row["dimensions"])
    raw_values = cast(dict[str, object], row["values"])
    dimensions = {dim: str(raw_dimensions[dim]) for dim in spec.dimensions}
    values = {col: _serialize_value(raw_values.get(col)) for col in spec.value_columns}
    return ThemeObservation(
        code=str(row["code"]),
        level=cast(TerritoryLevel, row["level"]),
        year=int(cast(int, row["year"])),
        dimensions=dimensions,
        values=values,
    )


def _validate_dimensions(
    spec: ThemeSpec,
    *,
    dwelling_type: DwellingType | None,
    sale_type: SaleType | None,
    segment: RentSegment | None,
) -> None:
    provided = {
        "dwelling_type": dwelling_type,
        "sale_type": sale_type,
        "segment": segment,
    }
    for name, value in provided.items():
        if value is not None and name not in spec.dimensions:
            supported = ", ".join(spec.dimensions) if spec.dimensions else "none"
            raise QueryValidationError(
                f"query.{name}",
                f"Dimension `{name}` is not supported by theme `{spec.code}` "
                f"(supported: {supported}).",
            )


def _validate_sort(spec: ThemeSpec, sort: str) -> None:
    if sort not in spec.sort_columns:
        allowed = ", ".join(spec.sort_columns)
        raise QueryValidationError(
            "query.sort",
            f"Unsupported sort field `{sort}` for theme `{spec.code}` (allowed: {allowed}).",
        )


def validate_theme_indicator_filters(theme: ThemeCode, filters: ThemeIndicatorFilters) -> None:
    """Validate sort column and dimension filters for a theme before acquiring a DB connection."""
    spec = THEME_REGISTRY[theme]
    _validate_dimensions(
        spec,
        dwelling_type=filters.dwelling_type,
        sale_type=filters.sale_type,
        segment=filters.segment,
    )
    _validate_sort(spec, filters.sort)


def validate_theme_comparison_selection(
    theme: ThemeCode, selection: ThemeComparisonSelection
) -> None:
    """Validate level and dimensions before acquiring a DB connection."""
    spec = THEME_REGISTRY[theme]
    if selection.level not in spec.levels:
        raise QueryValidationError(
            "query.level",
            f"Level `{selection.level}` is not supported by theme `{theme}`.",
        )
    _validate_dimensions(
        spec,
        dwelling_type=selection.dwelling_type,
        sale_type=selection.sale_type,
        segment=selection.segment,
    )


async def _load_years_cached(
    connection: AsyncConnection,
    published_entries: Sequence[tuple[ThemeSpec, int, str, datetime]],
) -> dict[ThemeCode, list[int]]:
    years_by_theme: dict[ThemeCode, list[int]] = {}
    misses: list[tuple[ThemeSpec, int, str, datetime]] = []

    for spec, pub_id, geo_version, published_at in published_entries:
        key: _YearsCacheKey = (spec.code, pub_id, geo_version, published_at)
        cached = _years_cache.get(key)
        if cached is not None:
            _years_cache.move_to_end(key)
            years_by_theme[spec.code] = list(cached)
        else:
            misses.append((spec, pub_id, geo_version, published_at))

    if misses:
        fetched = await themes_repo.get_years_by_publications(
            connection,
            [(spec, pub_id, geo_version) for spec, pub_id, geo_version, _ in misses],
        )
        for spec, pub_id, geo_version, published_at in misses:
            years = fetched.get(spec.code, [])
            years_by_theme[spec.code] = list(years)
            if years:
                key = (spec.code, pub_id, geo_version, published_at)
                _years_cache[key] = list(years)
                _years_cache.move_to_end(key)
                while len(_years_cache) > _YEARS_CACHE_MAX_SIZE:
                    _years_cache.popitem(last=False)

    return years_by_theme


async def _build_publications(
    connection: AsyncConnection,
    specs: Sequence[ThemeSpec],
    *,
    skip_years_for: frozenset[ThemeCode] = frozenset(),
) -> dict[ThemeCode, ThemePublication | None]:
    scopes = [spec.code for spec in specs]
    raw_publications = await themes_repo.get_publications(connection, scopes)
    publication_ids = [int(row["id"]) for row in raw_publications.values()]
    datasets_by_pub = await themes_repo.get_datasets_by_publications(connection, publication_ids)

    year_entries: list[tuple[ThemeSpec, int, str, datetime]] = []
    for spec in specs:
        row = raw_publications.get(spec.code)
        if row is not None and spec.code not in skip_years_for:
            year_entries.append(
                (spec, int(row["id"]), str(row["geography_version"]), row["published_at"])
            )
    years_by_theme = await _load_years_cached(connection, year_entries)

    result: dict[ThemeCode, ThemePublication | None] = {}
    for spec in specs:
        row = raw_publications.get(spec.code)
        if row is None:
            result[spec.code] = None
            continue
        pub_id = int(row["id"])
        geo_version = str(row["geography_version"])
        result[spec.code] = ThemePublication(
            id=str(pub_id),
            geography_version=geo_version,
            published_at=row["published_at"],
            years=years_by_theme.get(spec.code, []),
            datasets=[DatasetVersion.model_validate(ds) for ds in datasets_by_pub.get(pub_id, ())],
        )
    return result


def _group_definitions(
    rows: Sequence[RowMapping],
) -> dict[str, list[IndicatorDefinition]]:
    grouped: dict[str, list[IndicatorDefinition]] = {}
    for row in rows:
        definition = IndicatorDefinition.model_validate(row)
        grouped.setdefault(definition.theme, []).append(definition)
    return grouped


async def list_themes(
    connection: AsyncConnection,
    *,
    category: ThemeCategory | None = None,
    codes: Sequence[ThemeCode] | None = None,
) -> ThemeList:
    if codes is not None:
        specs: tuple[ThemeSpec, ...] = tuple(THEME_REGISTRY[code] for code in codes)
    elif category is not None:
        specs = tuple(spec for spec in THEME_SPECS if spec.category == category)
    else:
        specs = THEME_SPECS

    publications = await _build_publications(connection, specs)
    definitions = _group_definitions(
        await themes_repo.get_definitions(connection, [spec.code for spec in specs])
    )
    items = [
        ThemeSummary(
            theme=spec.code,
            label=spec.label,
            category=spec.category,
            levels=list(spec.levels),
            dimensions=list(spec.dimensions),
            publication=publications[spec.code],
            indicators=definitions.get(spec.code, []),
            method=spec.method,
            limits=spec.limits,
        )
        for spec in specs
    ]
    return ThemeList(items=items)


async def list_theme_indicators(
    connection: AsyncConnection,
    theme: ThemeCode,
    filters: ThemeIndicatorFilters,
    pagination: Pagination,
) -> ThemeIndicatorPage:
    validate_theme_indicator_filters(theme, filters)
    spec = THEME_REGISTRY[theme]

    publications = await _build_publications(connection, (spec,))
    publication = publications[theme]
    definitions = [
        IndicatorDefinition.model_validate(row)
        for row in await themes_repo.get_definitions(connection, (theme,))
    ]
    items: list[ThemeObservation] = []
    total = 0
    if publication is not None and (filters.level is None or filters.level in spec.levels):
        rows, total = await themes_repo.list_observations(
            connection,
            spec,
            filters,
            int(publication.id),
            publication.geography_version,
            pagination.limit,
            pagination.offset,
        )
        items = [_to_observation(spec, row) for row in rows]
    return ThemeIndicatorPage(
        theme=theme,
        items=items,
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
        publication=publication,
        indicators=definitions,
        method=spec.method,
        limits=spec.limits,
    )


def _comparison_status(
    theme: ThemeCode, observation: ThemeObservation | None
) -> Literal["available", "low_count", "missing"]:
    if observation is None:
        return "missing"
    if theme == "sales" and observation.values.get("q25_price_m2") is None:
        return "low_count"
    if theme == "energy" and observation.values.get("median_primary_energy_m2") is None:
        return "low_count"
    return "available"


async def compare_theme_territories(
    connection: AsyncConnection,
    theme: ThemeCode,
    selection: ThemeComparisonSelection,
) -> ThemeComparison:
    validate_theme_comparison_selection(theme, selection)
    spec = THEME_REGISTRY[theme]

    by_code = {
        str(row["code"]): Territory.model_validate(row)
        for row in await territories.get_territories(connection, selection.level, selection.codes)
    }
    missing_codes = [code for code in selection.codes if code not in by_code]
    if missing_codes:
        raise UnknownTerritoryError(f"Unknown {selection.level} codes: {', '.join(missing_codes)}.")

    publications = await _build_publications(connection, (spec,))
    publication = publications[theme]
    definitions = [
        IndicatorDefinition.model_validate(row)
        for row in await themes_repo.get_definitions(connection, (theme,))
    ]

    effective_dimensions = dict(spec.default_dimensions)
    if selection.dwelling_type is not None:
        effective_dimensions["dwelling_type"] = selection.dwelling_type
    if selection.sale_type is not None:
        effective_dimensions["sale_type"] = selection.sale_type
    if selection.segment is not None:
        effective_dimensions["segment"] = selection.segment

    year = selection.year
    if year is None and publication is not None and publication.years:
        year = publication.years[0]

    observations: dict[str, ThemeObservation] = {}
    if publication is not None and year is not None:
        filters = ThemeIndicatorFilters(
            level=selection.level,
            year=year,
            dwelling_type=cast(DwellingType | None, effective_dimensions.get("dwelling_type")),
            sale_type=cast(SaleType | None, effective_dimensions.get("sale_type")),
            segment=cast(RentSegment | None, effective_dimensions.get("segment")),
        )
        rows = await themes_repo.observations_for_codes(
            connection,
            spec,
            filters,
            int(publication.id),
            publication.geography_version,
            selection.codes,
        )
        observations = {str(row["code"]): _to_observation(spec, row) for row in rows}

    items = [
        ThemeComparisonRow(
            territory=by_code[code],
            observation=observations.get(code),
            status=_comparison_status(theme, observations.get(code)),
        )
        for code in selection.codes
    ]
    return ThemeComparison(
        theme=theme,
        items=items,
        year=year,
        dimensions=effective_dimensions,
        publication=publication,
        indicators=definitions,
        method=spec.method,
        limits=spec.limits,
    )


async def get_territory_profile(
    connection: AsyncConnection,
    level: TerritoryLevel,
    code: str,
    query: TerritoryProfileQuery,
) -> TerritoryProfile:
    territory_row = await territories.get_territory(connection, level, code)
    if territory_row is None:
        raise UnknownTerritoryError(f"Unknown territory: {level}/{code}.")
    territory = Territory.model_validate(territory_row)

    specs: tuple[ThemeSpec, ...] = (
        tuple(THEME_REGISTRY[theme] for theme in query.themes)
        if query.themes is not None
        else THEME_SPECS
    )
    out_of_level = frozenset(spec.code for spec in specs if level not in spec.levels)
    publications = await _build_publications(connection, specs, skip_years_for=out_of_level)
    definitions = _group_definitions(
        await themes_repo.get_definitions(connection, [spec.code for spec in specs])
    )

    batch_entries: list[tuple[ThemeSpec, int, str]] = []
    for spec in specs:
        publication = publications[spec.code]
        if publication is not None and level in spec.levels:
            batch_entries.append((spec, int(publication.id), publication.geography_version))
    rows_by_theme = await themes_repo.territory_observations_batch(
        connection, batch_entries, level, code, query.year
    )

    entries: list[TerritoryThemeEntry] = []
    for spec in specs:
        publication = publications[spec.code]
        theme_definitions = definitions.get(spec.code, [])
        if publication is None:
            entries.append(
                TerritoryThemeEntry(
                    theme=spec.code,
                    label=spec.label,
                    category=spec.category,
                    status="unpublished",
                    year=None,
                    observations=[],
                    publication=None,
                    indicators=theme_definitions,
                    method=spec.method,
                    limits=spec.limits,
                )
            )
            continue

        observations = [
            _to_batch_observation(spec, row) for row in rows_by_theme.get(spec.code, ())
        ]
        if spec.dimensions:
            observations.sort(
                key=lambda obs: tuple(obs.dimensions.get(dim, "") for dim in spec.dimensions)
            )
        entries.append(
            TerritoryThemeEntry(
                theme=spec.code,
                label=spec.label,
                category=spec.category,
                status="available" if observations else "missing",
                year=max((obs.year for obs in observations), default=None),
                observations=observations,
                publication=publication,
                indicators=theme_definitions,
                method=spec.method,
                limits=spec.limits,
            )
        )

    return TerritoryProfile(territory=territory, year=query.year, themes=entries)
