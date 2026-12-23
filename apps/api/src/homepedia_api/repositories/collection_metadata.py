import re
from typing import Any

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from homepedia_api.collection_models import (
    ManifestEntry,
    ManifestQuery,
    RejectionQuery,
    RejectionSummary,
)


async def list_manifests(
    mongo: AsyncMongoClient,
    page: ManifestQuery,
) -> tuple[list[ManifestEntry], int]:
    filters: dict[str, Any] = {}
    if page.source is not None:
        filters["source"] = page.source
    if page.run is not None:
        filters["run"] = page.run
    if query := page.q.strip():
        pattern = {"$regex": re.escape(query), "$options": "i"}
        filters["$or"] = [{"title": pattern}, {"key": pattern}]
    direction = ASCENDING if page.order == "asc" else DESCENDING
    collection = mongo["homepedia"]["manifests"]
    cursor = (
        collection.find(filters)
        .sort([(page.sort, direction), ("_id", DESCENDING)])
        .skip(page.offset)
        .limit(page.limit)
    )
    rows = await cursor.to_list()
    return [ManifestEntry.model_validate(row) for row in rows], await collection.count_documents(
        filters
    )


async def list_rejections(
    mongo: AsyncMongoClient, page: RejectionQuery
) -> tuple[list[RejectionSummary], int]:
    filters: dict[str, Any] = {}
    if page.dataset is not None:
        filters["dataset"] = page.dataset
    if query := page.q.strip():
        filters["$and"] = [{"dataset": {"$regex": re.escape(query), "$options": "i"}}]
    order = [("_id", DESCENDING)]
    if page.sort:
        order.insert(0, (page.sort, ASCENDING if page.order == "asc" else DESCENDING))
    collection = mongo["homepedia"]["rejects"]
    # Read the existing aggregate documents without returning the rejected source records.
    fields = dict.fromkeys(("run", "dataset", "version", "year", "reason", "mutations"), 1)
    cursor = collection.find(filters, fields).sort(order).skip(page.offset).limit(page.limit)
    rows: list[dict[str, Any]] = await cursor.to_list()
    return [RejectionSummary.model_validate(row) for row in rows], await collection.count_documents(
        filters
    )
