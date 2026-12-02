import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.sse import EventSourceResponse
from procrastinate import App, PsycopgConnector
from procrastinate.exceptions import ConnectorException
from psycopg import Error
from psycopg_pool import PoolTimeout
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from homepedia_api.auth import AdminDep, authenticate_request
from homepedia_api.collection_catalogue import collection_sources
from homepedia_api.collection_models import (
    CollectionPublication,
    CollectionRequest,
    CollectionSource,
    CollectionUpdate,
    ManifestPage,
    QueuedCollection,
    RejectionPage,
)
from homepedia_api.db import ConnectionDep
from homepedia_api.errors import PROBLEM_RESPONSE
from homepedia_api.pagination import PaginationDep
from homepedia_api.repositories.collection_metadata import list_manifests, list_rejections
from homepedia_api.repositories.collection_publications import current_publications
from homepedia_api.repositories.collection_queue import (
    CollectionConflictError,
    UnknownCollectionRunError,
    collection_update,
    enqueue_collection,
)

router = APIRouter(
    prefix="/v1/admin/collection",
    tags=["Admin collection"],
    responses={401: PROBLEM_RESPONSE, 403: PROBLEM_RESPONSE, 503: PROBLEM_RESPONSE},
)


@dataclass(frozen=True, slots=True)
class QueueAccess:
    app: App
    connector: PsycopgConnector


async def private_response(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"


router.dependencies.append(Depends(private_response))


def get_queue(request: Request) -> QueueAccess:
    return request.app.state.collection_queue


def get_mongo(request: Request) -> AsyncMongoClient:
    mongo: AsyncMongoClient | None = request.app.state.collection_mongo
    if mongo is None:
        raise HTTPException(503, "Collection metadata is unavailable")
    return mongo


QueueDep = Annotated[QueueAccess, Depends(get_queue)]
MongoDep = Annotated[AsyncMongoClient, Depends(get_mongo)]


@router.get("/sources", operation_id="listCollectionSources")
async def sources(_admin: AdminDep) -> list[CollectionSource]:
    return sorted(collection_sources().values(), key=lambda source: source.code)


@router.get("/runs", operation_id="listCollectionRuns")
async def runs(_admin: AdminDep, queue: QueueDep, page: PaginationDep) -> CollectionUpdate:
    try:
        return await collection_update(queue.connector, page.limit, page.offset)
    except (ConnectorException, Error, PoolTimeout) as exc:
        raise HTTPException(503, "Collection queue is unavailable") from exc


@router.get(
    "/events",
    operation_id="streamCollectionUpdates",
    response_class=EventSourceResponse,
)
async def events(
    request: Request,
    admin: AdminDep,
    queue: QueueDep,
) -> AsyncIterator[CollectionUpdate]:
    last: CollectionUpdate | None = None
    # Reconnect regularly so the client can send a fresh Clerk session token.
    for poll in range(10):
        if poll:
            await asyncio.sleep(2)
            try:
                current_admin = await authenticate_request(request)
            except HTTPException:
                return
            if not current_admin.is_admin or current_admin.subject != admin.subject:
                return
        try:
            update = await collection_update(queue.connector, limit=21, offset=0)
        except (ConnectorException, Error, PoolTimeout):
            return
        if update != last:
            yield update
            last = update


@router.post(
    "/runs",
    operation_id="queueCollectionRun",
    status_code=202,
    responses={404: PROBLEM_RESPONSE, 409: PROBLEM_RESPONSE, 422: PROBLEM_RESPONSE},
)
async def queue_run(body: CollectionRequest, admin: AdminDep, queue: QueueDep) -> QueuedCollection:
    if body.source not in collection_sources():
        raise HTTPException(404, "Unknown collection source")
    try:
        job_id = await enqueue_collection(
            queue.app, queue.connector, body.source, admin.subject, body.retry_of
        )
    except UnknownCollectionRunError as exc:
        raise HTTPException(404, "Unknown collection run") from exc
    except CollectionConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ConnectorException, Error, PoolTimeout) as exc:
        raise HTTPException(503, "Collection queue is unavailable") from exc
    return QueuedCollection(id=job_id)


@router.get("/manifests", operation_id="listCollectionManifests")
async def manifests(
    _admin: AdminDep,
    mongo: MongoDep,
    page: PaginationDep,
    source: Annotated[str | None, Query(max_length=64)] = None,
    run: Annotated[str | None, Query(max_length=64)] = None,
) -> ManifestPage:
    try:
        items, total = await list_manifests(mongo, page, source, run)
    except PyMongoError as exc:
        raise HTTPException(503, "Collection manifests are unavailable") from exc
    return ManifestPage(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/rejections", operation_id="listCollectionRejections")
async def rejections(
    _admin: AdminDep,
    mongo: MongoDep,
    page: PaginationDep,
    dataset: Annotated[str | None, Query(max_length=64)] = None,
) -> RejectionPage:
    try:
        items, total = await list_rejections(mongo, page, dataset)
    except PyMongoError as exc:
        raise HTTPException(503, "Collection rejections are unavailable") from exc
    return RejectionPage(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/publications", operation_id="listCollectionPublications")
async def publications(_admin: AdminDep, connection: ConnectionDep) -> list[CollectionPublication]:
    return await current_publications(connection)
