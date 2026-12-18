from collections.abc import Sequence
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.collection import AsyncCollection
from sqlalchemy import RowMapping, Select, func, select
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.db import postgis
from homepedia_api.pagination import Pagination
from homepedia_api.repositories.territories import CURRENT_VINTAGE
from homepedia_api.tables import t_publications as publications
from homepedia_api.tables import t_urban_zones as urban_zones
from homepedia_api.urban_planning_models import (
    Passage,
    PassageQuery,
    UrbanPlanningCoverage,
    UrbanZoneQuery,
)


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


async def get_zoning_publication(connection: AsyncConnection) -> RowMapping | None:
    """Return the active published zoning release in the current geography vintage, if any."""
    statement = select(
        publications.c.id,
        publications.c.geography_version,
        publications.c.published_at,
    ).where(
        publications.c.scope == "zoning",
        publications.c.status == "published",
        publications.c.geography_version == CURRENT_VINTAGE,
    )
    return (await connection.execute(statement)).mappings().one_or_none()


def zone_filter_selection(publication_id: int, query: UrbanZoneQuery) -> Select[Any]:
    """Lightweight filtered selection without TOASTed geometry or PostGIS projections."""
    statement = select(
        urban_zones.c.publication_id,
        urban_zones.c.gid,
        urban_zones.c.zone_type,
        urban_zones.c.label,
    ).where(
        urban_zones.c.publication_id == publication_id,
        urban_zones.c.commune_code == query.commune,
    )
    if query.zone_type is not None:
        statement = statement.where(urban_zones.c.zone_type == query.zone_type)
    if query.label is not None:
        statement = statement.where(urban_zones.c.label == query.label)
    return statement


async def list_zones(
    connection: AsyncConnection,
    publication_id: int,
    query: UrbanZoneQuery,
    pagination: Pagination,
) -> tuple[Sequence[RowMapping], int]:
    """Paginate filtered zone keys first, then evaluate PostGIS projections only on the page."""
    filtered = zone_filter_selection(publication_id, query)
    total_stmt = select(func.count()).select_from(filtered.subquery())

    page_keys = (
        filtered.order_by(
            urban_zones.c.zone_type,
            urban_zones.c.label,
            urban_zones.c.gid,
        )
        .limit(pagination.limit)
        .offset(pagination.offset)
        .subquery("page_keys")
    )

    area_ha = (postgis.st_area(urban_zones.c.geometry, True) / 10000.0).label("area_ha")
    columns: list[Any] = [
        urban_zones.c.gid,
        urban_zones.c.plan,
        urban_zones.c.commune_code,
        urban_zones.c.label,
        urban_zones.c.description,
        urban_zones.c.zone_type,
        urban_zones.c.validated_on,
        area_ha,
    ]
    if query.include_geometry:
        geometry = (
            postgis.st_simplifypreservetopology(urban_zones.c.geometry, query.simplify_tolerance)
            if query.simplify_tolerance > 0
            else urban_zones.c.geometry
        )
        columns.append(postgis.st_asgeojson(geometry, 6).label("geometry_json"))

    page_stmt = (
        select(*columns)
        .select_from(
            page_keys.join(
                urban_zones,
                (urban_zones.c.publication_id == page_keys.c.publication_id)
                & (urban_zones.c.gid == page_keys.c.gid),
            )
        )
        .order_by(
            urban_zones.c.zone_type,
            urban_zones.c.label,
            urban_zones.c.gid,
        )
    )
    rows = (await connection.execute(page_stmt)).mappings().all()
    return rows, (await connection.execute(total_stmt)).scalar_one()


async def zone_summary(
    connection: AsyncConnection, publication_id: int, commune: str
) -> Sequence[RowMapping]:
    """Summarize distinct zone labels and types for a commune."""
    statement = (
        select(
            urban_zones.c.label,
            urban_zones.c.zone_type,
            func.count().label("zones_count"),
            (func.sum(postgis.st_area(urban_zones.c.geometry, True)) / 10000.0).label(
                "total_area_ha"
            ),
        )
        .where(
            urban_zones.c.publication_id == publication_id,
            urban_zones.c.commune_code == commune,
        )
        .group_by(urban_zones.c.zone_type, urban_zones.c.label)
        .order_by(urban_zones.c.zone_type, urban_zones.c.label)
    )
    return (await connection.execute(statement)).mappings().all()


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
