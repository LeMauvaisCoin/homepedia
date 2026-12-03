from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import PageParameters
from homepedia_api.public_models import (
    Catalogue,
    Comparison,
    ComparisonSelection,
    IndicatorFilters,
    IndicatorPage,
)
from homepedia_api.services import public

router = APIRouter(prefix="/v1", tags=["published data"])


class IndicatorQuery(IndicatorFilters, PageParameters):
    """Filter and paginate the complete result set."""


@router.get(
    "/catalogue",
    operation_id="getCatalogue",
    summary="Get indicator catalogue and current sales publication",
    responses={503: PROBLEM_RESPONSE},
)
async def get_catalogue(connection: ConnectionDep) -> Catalogue:
    return await public.get_catalogue(connection)


@router.get(
    "/indicators",
    operation_id="listIndicators",
    summary="List published sales observations",
    responses={422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def list_indicators(
    connection: ConnectionDep,
    filters: Annotated[IndicatorQuery, Query()],
) -> IndicatorPage:
    return await public.list_indicators(connection, filters, filters.pagination)


@router.get(
    "/comparison",
    operation_id="compareCommunes",
    summary="Compare two to four communes on the same sales period",
    responses={404: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def compare_communes(
    connection: ConnectionDep,
    selection: Annotated[ComparisonSelection, Query()],
) -> Comparison:
    try:
        return await public.compare_communes(connection, selection)
    except public.UnknownCommunesError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
