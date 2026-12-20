from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import ExplorerPageParameters
from homepedia_api.public_models import (
    TerritoryCode,
    TerritoryFilters,
    TerritoryLevel,
    TerritoryPage,
)
from homepedia_api.services import public
from homepedia_api.services import themes as themes_service
from homepedia_api.theme_models import TerritoryProfile, TerritoryProfileQuery

router = APIRouter(prefix="/v1", tags=["territories"])


class TerritoryQuery(TerritoryFilters, ExplorerPageParameters):
    """Filter and paginate the complete result set."""


@router.get(
    "/territories",
    operation_id="listTerritories",
    summary="List territories",
    responses={422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def list_territories(
    connection: ConnectionDep,
    filters: Annotated[TerritoryQuery, Query()],
) -> TerritoryPage:
    return await public.list_territories(connection, filters, filters.pagination)


@router.get(
    "/territories/{level}/{code}/profile",
    operation_id="getTerritoryProfile",
    summary="Get the complete multi-theme indicator profile for a territory",
    description="Aggregates the latest published observations (or a requested year) across all 29 "
    "indicator themes, or a filtered subset of themes, for one territory in the current geography.",
    responses={404: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)
async def get_territory_profile(
    connection: ConnectionDep,
    level: Annotated[TerritoryLevel, Path(description="Geographic level.", examples=["commune"])],
    code: Annotated[
        TerritoryCode,
        Path(description="Official geographic code, kept as a string.", examples=["01053"]),
    ],
    query: Annotated[TerritoryProfileQuery, Query()],
) -> TerritoryProfile:
    try:
        return await themes_service.get_territory_profile(connection, level, code, query)
    except themes_service.UnknownTerritoryError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
