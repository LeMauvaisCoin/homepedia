from typing import Annotated

from fastapi import APIRouter, Query

from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import PageParameters
from homepedia_api.public_models import TerritoryFilters, TerritoryPage
from homepedia_api.services import public

router = APIRouter(prefix="/v1", tags=["territories"])


class TerritoryQuery(TerritoryFilters, PageParameters):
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
