from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.collection_models import CollectionPublication, CollectionPublicationDataset
from homepedia_api.tables import t_datasets, t_publication_datasets, t_publications


async def current_publications(connection: AsyncConnection) -> list[CollectionPublication]:
    publications = t_publications
    links = t_publication_datasets
    datasets = t_datasets
    statement = (
        select(
            publications.c.id,
            publications.c.scope,
            publications.c.geography_version,
            publications.c.published_at,
            datasets.c.source_code,
            datasets.c.version,
        )
        .select_from(
            publications.outerjoin(links, links.c.publication_id == publications.c.id).outerjoin(
                datasets, datasets.c.id == links.c.dataset_id
            )
        )
        .where(publications.c.status == "published")
        .order_by(publications.c.scope, datasets.c.source_code, datasets.c.version)
    )
    result: dict[int, CollectionPublication] = {}
    for row in await connection.execute(statement):
        if row.id not in result:
            result[row.id] = CollectionPublication(
                id=row.id,
                scope=row.scope,
                geography_version=row.geography_version,
                published_at=row.published_at,
                datasets=[],
            )
        if row.source_code is not None:
            result[row.id].datasets.append(
                CollectionPublicationDataset(source_code=row.source_code, version=row.version)
            )
    return list(result.values())
