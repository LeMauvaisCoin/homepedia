from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.repositories import urban_planning
from homepedia_api.services import urban_planning as urban_planning_service
from homepedia_api.urban_planning_models import (
    CommuneCode,
    PassagePage,
    PassageQuery,
    UrbanPlanningCoverage,
    UrbanZonePage,
    UrbanZoneQuery,
)

router = APIRouter(
    prefix="/v1/urban-planning",
    tags=["urban planning"],
    responses={503: PROBLEM_RESPONSE},
)


def get_documents(request: Request) -> AsyncMongoClient:
    mongo: AsyncMongoClient | None = request.app.state.collection_mongo
    if mongo is None:
        raise HTTPException(503, "Urban planning documents are unavailable")
    return mongo


DocumentsDep = Annotated[AsyncMongoClient, Depends(get_documents)]


@router.get(
    "/passages",
    operation_id="listUrbanPlanningPassages",
    summary="Search the passages of the PLU regulations that apply to a commune",
    description="Passages of the written regulations, split by zone and theme, quoted as "
    "written with their page. Themes come from keyword rules and OCR text may hold reading "
    "errors: the PDF page stays the reference. A commune without a published regulation "
    "returns an empty page.",
    responses={422: PROBLEM_RESPONSE},
)
async def list_passages(
    connection: ConnectionDep,
    mongo: DocumentsDep,
    query: Annotated[PassageQuery, Query()],
) -> PassagePage:
    plans = await urban_planning.zoned_communes(connection, query.commune)
    if not plans:
        return PassagePage(items=[], total=0, limit=query.limit, offset=query.offset)
    try:
        items, total = await urban_planning.list_passages(
            mongo, sorted(plans), query, query.pagination
        )
    except PyMongoError as exc:
        raise HTTPException(503, "Urban planning documents are unavailable") from exc
    return PassagePage(items=items, total=total, limit=query.limit, offset=query.offset)


@router.get(
    "/coverage",
    operation_id="getUrbanPlanningCoverage",
    summary="Get the coverage of the published PLU regulations",
    responses={422: PROBLEM_RESPONSE},
)
async def get_coverage(
    connection: ConnectionDep,
    mongo: DocumentsDep,
    commune: Annotated[CommuneCode | None, Query(examples=["01053"])] = None,
) -> UrbanPlanningCoverage:
    communes = await urban_planning.zoned_communes(connection, commune)
    try:
        return await urban_planning.coverage(mongo, communes, commune)
    except PyMongoError as exc:
        raise HTTPException(503, "Urban planning documents are unavailable") from exc


@router.get(
    "/zones",
    operation_id="listUrbanPlanningZones",
    summary="List published PostGIS urban planning zones for a commune",
    description="Returns paginated PLU/PLUi zoning polygons for a commune, with an optional "
    "simplified WGS 84 GeoJSON geometry and a full summary of distinct zone labels and types. "
    "Backed by PostgreSQL/PostGIS; does not require MongoDB.",
    responses={422: PROBLEM_RESPONSE},
)
async def list_zones(
    connection: ConnectionDep,
    query: Annotated[UrbanZoneQuery, Query()],
) -> UrbanZonePage:
    return await urban_planning_service.list_urban_zones(connection, query, query.pagination)
