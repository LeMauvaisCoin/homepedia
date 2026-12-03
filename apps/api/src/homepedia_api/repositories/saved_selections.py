from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, insert, select
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api import tables
from homepedia_api.pagination import Pagination


async def list_saved_selections(
    connection: AsyncConnection, owner: str, pagination: Pagination
) -> tuple[list[RowMapping], int]:
    table = tables.t_saved_selections
    owner_filter = table.c.owner_subject == owner
    query = (
        select(table.c.id, table.c.name, table.c.selection, table.c.created_at)
        .where(owner_filter)
        .order_by(table.c.created_at.desc(), table.c.id.desc())
        .limit(pagination.limit)
        .offset(pagination.offset)
    )
    items = list((await connection.execute(query)).mappings())
    total = await connection.scalar(select(func.count()).select_from(table).where(owner_filter))
    return items, int(total or 0)


async def create_saved_selection(
    connection: AsyncConnection, owner: str, name: str, selection: dict[str, Any]
) -> RowMapping:
    table = tables.t_saved_selections
    query = (
        insert(table)
        .values(owner_subject=owner, name=name, selection=selection)
        .returning(table.c.id, table.c.name, table.c.selection, table.c.created_at)
    )
    row = (await connection.execute(query)).mappings().one()
    await connection.commit()
    return row


async def delete_saved_selection(
    connection: AsyncConnection, owner: str, selection_id: UUID
) -> bool:
    table = tables.t_saved_selections
    query = (
        delete(table)
        .where(table.c.owner_subject == owner, table.c.id == selection_id)
        .returning(table.c.id)
    )
    deleted_id = await connection.scalar(query)
    await connection.commit()
    return deleted_id is not None
