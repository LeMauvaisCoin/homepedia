from collections.abc import Sequence

from sqlalchemy import RowMapping, Select, func, select
from sqlalchemy.ext.asyncio import AsyncConnection


async def read_page(
    connection: AsyncConnection, ordered: Select, limit: int, offset: int
) -> tuple[Sequence[RowMapping], int]:
    """Skip the count query when the page reaches the end of the result set."""
    page = ordered.limit(limit + 1).offset(offset)
    rows = (await connection.execute(page)).mappings().all()
    if len(rows) <= limit and (rows or offset == 0):
        return rows, offset + len(rows)

    # A full page with a successor or an offset past the last row needs an exact count.
    total = select(func.count()).select_from(ordered.order_by(None).subquery())
    return rows[:limit], (await connection.execute(total)).scalar_one()
