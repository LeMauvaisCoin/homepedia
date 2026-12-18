import json

from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.pagination import Pagination
from homepedia_api.public_models import DatasetVersion
from homepedia_api.repositories import themes as themes_repo
from homepedia_api.repositories import urban_planning
from homepedia_api.theme_models import PublicationInfo
from homepedia_api.urban_planning_models import (
    GeoJsonGeometry,
    UrbanZone,
    UrbanZonePage,
    UrbanZoneQuery,
    UrbanZoneSummary,
)


async def list_urban_zones(
    connection: AsyncConnection,
    query: UrbanZoneQuery,
    pagination: Pagination,
) -> UrbanZonePage:
    pub_row = await urban_planning.get_zoning_publication(connection)
    if pub_row is None:
        return UrbanZonePage(
            commune=query.commune,
            items=[],
            summary=[],
            total=0,
            limit=pagination.limit,
            offset=pagination.offset,
            publication=None,
        )

    pub_id = int(pub_row["id"])
    datasets_by_pub = await themes_repo.get_datasets_by_publications(connection, (pub_id,))
    publication = PublicationInfo(
        id=str(pub_id),
        geography_version=str(pub_row["geography_version"]),
        published_at=pub_row["published_at"],
        datasets=[DatasetVersion.model_validate(ds) for ds in datasets_by_pub.get(pub_id, ())],
    )

    rows, total = await urban_planning.list_zones(connection, pub_id, query, pagination)
    summary_rows = await urban_planning.zone_summary(connection, pub_id, query.commune)

    items = [
        UrbanZone(
            gid=int(row["gid"]),
            plan=str(row["plan"]),
            document_plan=urban_planning.document_plan(str(row["plan"])),
            commune_code=str(row["commune_code"]),
            label=str(row["label"]),
            description=row["description"],
            zone_type=row["zone_type"],
            validated_on=row["validated_on"],
            area_ha=round(float(row["area_ha"]), 4),
            geometry=(
                GeoJsonGeometry.model_validate(json.loads(row["geometry_json"]))
                if query.include_geometry and row.get("geometry_json") is not None
                else None
            ),
        )
        for row in rows
    ]
    summary = [
        UrbanZoneSummary(
            label=str(row["label"]),
            zone_type=row["zone_type"],
            zones_count=int(row["zones_count"]),
            total_area_ha=round(float(row["total_area_ha"]), 4),
        )
        for row in summary_rows
    ]
    return UrbanZonePage(
        commune=query.commune,
        items=items,
        summary=summary,
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
        publication=publication,
    )
