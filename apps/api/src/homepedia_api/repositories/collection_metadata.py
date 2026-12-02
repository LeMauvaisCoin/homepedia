from typing import Any

from pymongo import DESCENDING, AsyncMongoClient

from homepedia_api.collection_models import ManifestEntry, RejectionSummary
from homepedia_api.pagination import Pagination


async def list_manifests(
    mongo: AsyncMongoClient,
    pagination: Pagination,
    source: str | None,
    run: str | None,
) -> tuple[list[ManifestEntry], int]:
    filters: dict[str, str] = {}
    if source is not None:
        filters["source"] = source
    if run is not None:
        filters["run"] = run
    collection = mongo["homepedia"]["manifests"]
    cursor = (
        collection.find(filters)
        .sort([("run_at", DESCENDING), ("_id", DESCENDING)])
        .skip(pagination.offset)
        .limit(pagination.limit)
    )
    rows = await cursor.to_list()
    return [ManifestEntry.model_validate(row) for row in rows], await collection.count_documents(
        filters
    )


async def list_rejections(
    mongo: AsyncMongoClient, pagination: Pagination, dataset: str | None
) -> tuple[list[RejectionSummary], int]:
    filters = {"dataset": dataset} if dataset is not None else {}
    collection = mongo["homepedia"]["rejects"]
    # Read the existing aggregate documents without returning the rejected source records.
    fields = dict.fromkeys(("run", "dataset", "version", "year", "reason", "mutations"), 1)
    cursor = (
        collection.find(filters, fields)
        .sort("_id", DESCENDING)
        .skip(pagination.offset)
        .limit(pagination.limit)
    )
    rows: list[dict[str, Any]] = await cursor.to_list()
    return [RejectionSummary.model_validate(row) for row in rows], await collection.count_documents(
        filters
    )
