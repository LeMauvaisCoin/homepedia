import asyncio
from collections.abc import Awaitable
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from homepedia_api.auth import CurrentUserDep
from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.public_models import ComparisonSelection
from homepedia_api.services import csv_export, public


class CsvResponse(Response):
    media_type = "text/csv"


router = APIRouter(
    prefix="/v1/exports",
    tags=["exports"],
    responses={401: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)


async def _download(result: Awaitable[str], filename: str) -> Response:
    try:
        async with asyncio.timeout(csv_export.EXPORT_TIMEOUT_SECONDS):
            content = await result
    except TimeoutError as error:
        raise HTTPException(
            503, detail="Export timed out. Narrow the selection and retry."
        ) from error
    except csv_export.TooManyTerritoriesError as error:
        raise HTTPException(413, detail=str(error)) from error
    except public.UnknownCommunesError as error:
        raise HTTPException(404, detail=str(error)) from error
    return CsvResponse(
        content,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}.csv"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get(
    "/territories",
    operation_id="exportTerritories",
    summary="Export every filtered commune as CSV",
    response_class=CsvResponse,
    responses={413: PROBLEM_RESPONSE},
)
async def export_territories(
    _principal: CurrentUserDep,
    connection: ConnectionDep,
    filters: Annotated[csv_export.ExportFilters, Query()],
) -> Response:
    return await _download(csv_export.export_search(connection, filters), "homepedia-communes")


@router.get(
    "/comparison",
    operation_id="exportComparison",
    summary="Export a commune comparison as CSV",
    response_class=CsvResponse,
    responses={404: PROBLEM_RESPONSE},
)
async def export_comparison(
    _principal: CurrentUserDep,
    connection: ConnectionDep,
    selection: Annotated[ComparisonSelection, Query()],
) -> Response:
    return await _download(
        csv_export.export_comparison(connection, selection), "homepedia-comparaison"
    )
