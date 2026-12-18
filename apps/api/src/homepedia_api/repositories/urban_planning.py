from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.pagination import Pagination
from homepedia_api.tables import t_publications as publications
from homepedia_api.tables import t_urban_zones as urban_zones
from homepedia_api.urban_planning_models import Passage, PassageQuery, UrbanPlanningCoverage


def _corpus(mongo: AsyncMongoClient) -> AsyncCollection:
    return mongo["homepedia"]["plu_corpus"]


GPU_FILES = "https://www.geoportail-urbanisme.gouv.fr/api/document/{version}/files/{file}"


def document_plan(zoning_plan: str) -> str:
    """The Géoportail partition of a zoning plan, as the regulations are stored under.

    The zoning names a plan `<siren>_<type>_<date>[_<sector>]`, or by its partition
    `DU_<code>[_<sector>]`; the regulations always use the partition.
    """
    parts = zoning_plan.split("_")
    if parts[0] == "DU":
        return zoning_plan
    return "_".join(["DU", parts[0], *parts[3:4]])


async def zoned_communes(
    connection: AsyncConnection, commune: str | None = None
) -> dict[str, set[str]]:
    """The communes of the published zoning, by Géoportail partition."""
    statement = (
        select(urban_zones.c.plan, urban_zones.c.commune_code)
        .distinct()
        .join(publications, publications.c.id == urban_zones.c.publication_id)
        .where(
            publications.c.scope == "zoning",
            publications.c.status == "published",
            urban_zones.c.commune_code.is_not(None),
        )
    )
    if commune is not None:
        statement = statement.where(urban_zones.c.commune_code == commune)
    communes: dict[str, set[str]] = {}
    for plan, code in await connection.execute(statement):
        communes.setdefault(document_plan(plan), set()).add(code)
    return communes


async def list_passages(
    mongo: AsyncMongoClient, plans: list[str], query: PassageQuery, pagination: Pagination
) -> tuple[list[Passage], int]:
    passage: dict[str, str] = {}
    if query.zone is not None:
        passage["zone"] = query.zone
    if query.theme is not None:
        passage["theme"] = query.theme
    # An annex (risk prevention plan, advertising, water...) is kept but has no passage.
    pages: dict[str, Any] = {"plan": {"$in": plans}, "kind": "plu"}
    if passage:
        pages["passages"] = {"$elemMatch": passage}
    order: dict[str, Any] = {"plan": 1, "file": 1, "page": 1, "passages.start": 1}
    if query.q is not None:
        pages["$text"] = {"$search": query.q}
        order = {"score": {"$meta": "textScore"}, **order}
    pipeline: list[dict[str, Any]] = [
        {"$match": pages},
        {"$unwind": "$passages"},
        {"$match": {f"passages.{key}": value for key, value in passage.items()}},
        {"$sort": order},
        {
            "$facet": {
                "items": [
                    {"$skip": pagination.offset},
                    {"$limit": pagination.limit},
                    {
                        "$project": {
                            "_id": 0,
                            "plan": 1,
                            "version": 1,
                            "file": 1,
                            "page": 1,
                            "zone": "$passages.zone",
                            "theme": "$passages.theme",
                            "text": {
                                "$substrCP": [
                                    "$text",
                                    "$passages.start",
                                    {"$subtract": ["$passages.end", "$passages.start"]},
                                ]
                            },
                            "text_source": {
                                "$cond": [{"$ifNull": ["$method.ocr", False]}, "ocr", "text_layer"]
                            },
                        }
                    },
                ],
                "total": [{"$count": "count"}],
            }
        },
    ]
    result = await (await _corpus(mongo).aggregate(pipeline)).to_list()
    facet = result[0]
    items = [
        Passage(
            **row,
            source_url=GPU_FILES.format(version=row["version"], file=row["file"])
            + f"#page={row['page']}",
        )
        for row in facet["items"]
    ]
    return items, facet["total"][0]["count"] if facet["total"] else 0


async def coverage(
    mongo: AsyncMongoClient, communes: dict[str, set[str]], commune: str | None
) -> UrbanPlanningCoverage:
    pages: dict[str, Any] = {} if commune is None else {"plan": {"$in": list(communes)}}
    pipeline: list[dict[str, Any]] = [
        {"$match": pages},
        {
            "$group": {
                "_id": "$kind",
                "plans": {"$addToSet": "$plan"},
                "files": {"$addToSet": "$key"},
                "pages": {"$sum": 1},
                "scanned_pages": {"$sum": {"$cond": ["$scanned", 1, 0]}},
                "ocr_pages": {"$sum": {"$cond": [{"$ifNull": ["$method.ocr", False]}, 1, 0]}},
                "split_pages": {
                    "$sum": {"$cond": [{"$ifNull": ["$method.passages", False]}, 1, 0]}
                },
                "passage_methods": {"$addToSet": "$method.passages"},
            }
        },
    ]
    kinds = {row["_id"]: row for row in await (await _corpus(mongo).aggregate(pipeline)).to_list()}
    row: dict[str, Any] = kinds.get("plu", {})
    published = set(row.get("plans", []))
    return UrbanPlanningCoverage(
        commune=commune,
        communes=len(
            set().union(*(codes for plan, codes in communes.items() if plan in published))
        ),
        plans=len(published),
        regulations=len(row.get("files", [])),
        annexes=len(kinds.get("annex", {}).get("files", [])),
        pages=row.get("pages", 0),
        scanned_pages=row.get("scanned_pages", 0),
        ocr_pages=row.get("ocr_pages", 0),
        split_pages=row.get("split_pages", 0),
        passage_methods=sorted(row.get("passage_methods", [])),
    )
