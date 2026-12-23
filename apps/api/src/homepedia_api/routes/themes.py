from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query

from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import ExplorerPageParameters
from homepedia_api.services import themes as themes_service
from homepedia_api.theme_models import (
    ThemeCategory,
    ThemeCode,
    ThemeComparison,
    ThemeComparisonSelection,
    ThemeIndicatorFilters,
    ThemeIndicatorPage,
    ThemeList,
)

router = APIRouter(prefix="/v1/themes", tags=["themes"])


class ThemeIndicatorQuery(ThemeIndicatorFilters, ExplorerPageParameters):
    """Filter, sort and paginate observations for any indicator theme."""


def _validated_theme_indicators(
    theme: Annotated[ThemeCode, Path(description="Indicator theme code.", examples=["income"])],
    filters: Annotated[ThemeIndicatorQuery, Query()],
) -> tuple[ThemeCode, ThemeIndicatorQuery]:
    themes_service.validate_theme_indicator_filters(theme, filters)
    return theme, filters


def _validated_theme_comparison(
    theme: Annotated[ThemeCode, Path(description="Indicator theme code.", examples=["income"])],
    selection: Annotated[ThemeComparisonSelection, Query()],
) -> tuple[ThemeCode, ThemeComparisonSelection]:
    themes_service.validate_theme_comparison_selection(theme, selection)
    return theme, selection


@router.get(
    "",
    operation_id="listThemes",
    summary="List all published indicator themes and their active publications",
    description="Returns all 29 indicator themes with their categories, supported geographic "
    "levels, dimensions, indicator definitions, sources, methods, limits and active publications.",
    responses={422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def list_themes(
    connection: ConnectionDep,
    category: Annotated[
        ThemeCategory | None,
        Query(description="Optional functional category filter."),
    ] = None,
) -> ThemeList:
    return await themes_service.list_themes(connection, category=category)


@router.get(
    "/{theme}/indicators",
    operation_id="listThemeIndicators",
    summary="List published indicator observations for any theme",
    description="Returns paginated observations for the requested theme from its active "
    "publication, with dynamic sorting restricted to the theme's columns and full provenance.",
    responses={422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def list_theme_indicators(
    validated: Annotated[
        tuple[ThemeCode, ThemeIndicatorQuery], Depends(_validated_theme_indicators)
    ],
    connection: ConnectionDep,
) -> ThemeIndicatorPage:
    theme, filters = validated
    return await themes_service.list_theme_indicators(
        connection, theme, filters, filters.pagination
    )


@router.get(
    "/{theme}/comparison",
    operation_id="compareThemeTerritories",
    summary="Compare two to four territories on any indicator theme",
    description="Compares two to four distinct territories at one level for the same year and "
    "dimensions in the requested order, preserving missing and withheld values without "
    "substituting zero.",
    responses={404: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def compare_theme_territories(
    validated: Annotated[
        tuple[ThemeCode, ThemeComparisonSelection], Depends(_validated_theme_comparison)
    ],
    connection: ConnectionDep,
) -> ThemeComparison:
    theme, selection = validated
    try:
        return await themes_service.compare_theme_territories(connection, theme, selection)
    except themes_service.UnknownTerritoryError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
