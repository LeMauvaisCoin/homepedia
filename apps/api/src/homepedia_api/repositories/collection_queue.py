from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta

from procrastinate import App, PsycopgConnector, exceptions
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from sqlalchemy import Select, String, column, literal_column, or_, select, text
from sqlalchemy.dialects import postgresql

from homepedia_api.collection_models import (
    CollectionRun,
    CollectionUpdate,
    CollectionWorkerStatus,
    RunQuery,
)

QUEUE = "bronze"
TASK = "homepedia.collect_bronze"
HEARTBEAT_LIMIT = timedelta(seconds=90)
# Bigint advisory locks are scoped to this database. Reserve a negative range
# for collection jobs so the lock can be held by the collector's DB session.
EXECUTION_LOCK_BASE = -(2**62)

RUN_SELECT = (
    text("""
    select r.*, r.job_id as id,
           case when j.status = 'doing'
                     and (w.last_heartbeat is null or w.last_heartbeat < :cutoff)
                then 'stalled' else j.status::text end as status,
           exists(select from collection_runs retry where retry.retry_of = r.job_id) as retried,
           (select max(e.at) from procrastinate_events e
             where e.job_id = r.job_id and e.type = 'started') as started_at,
           (select max(e.at) from procrastinate_events e
             where e.job_id = r.job_id
               and e.type in ('failed', 'succeeded', 'aborted', 'cancelled')) as finished_at
      from collection_runs r
      join procrastinate_jobs j on j.id = r.job_id
      left join procrastinate_workers w on w.id = j.worker_id
""")
    .columns(
        column("id"),
        column("source", String),
        column("requested_at"),
        column("status"),
        column("completed_files"),
    )
    .subquery("runs")
)

# Procrastinate owns the connection and the private queue schema.
RUNS = select(literal_column("runs.*")).select_from(RUN_SELECT)


def run_page(query: RunQuery) -> Select:
    columns = RUN_SELECT.c
    statement = RUNS
    if term := query.q.strip():
        statement = statement.where(
            or_(
                columns.source.icontains(term, autoescape=True),
                columns.id.cast(String).contains(term.removeprefix("#") or term, autoescape=True),
            )
        )
    key = columns[query.sort]
    direction = key.asc() if query.order == "asc" else key.desc()
    return statement.order_by(direction, columns.id.desc()).limit(query.limit).offset(query.offset)


class CollectionConflictError(Exception):
    pass


class UnknownCollectionRunError(Exception):
    pass


def make_queue(database_url: str) -> tuple[App, PsycopgConnector]:
    connector = PsycopgConnector(
        conninfo=database_url,
        kwargs={
            "options": "-c search_path=collection_queue,pg_catalog",
            "prepare_threshold": None,
        },
        min_size=0,
        max_size=5,
        timeout=3,
    )
    return App(connector=connector), connector


async def collection_update(connector: PsycopgConnector, query: RunQuery) -> CollectionUpdate:
    cutoff = datetime.now(UTC) - HEARTBEAT_LIMIT
    async with (
        connector.pool.connection() as connection,
        connection.cursor(row_factory=dict_row) as cursor,
    ):
        await cursor.execute("select max(last_heartbeat) as heartbeat from procrastinate_workers")
        heartbeat = await cursor.fetchone()
        last_heartbeat = heartbeat["heartbeat"] if heartbeat else None
        page = run_page(query).params(cutoff=cutoff).compile(dialect=postgresql.dialect())
        await cursor.execute(str(page).encode(), page.params)
        return CollectionUpdate(
            worker=CollectionWorkerStatus(
                available=last_heartbeat is not None and last_heartbeat >= cutoff,
                last_heartbeat=last_heartbeat,
            ),
            runs=[CollectionRun.model_validate(row) for row in await cursor.fetchall()],
        )


async def prepare_retry(connection: AsyncConnection, previous_id: int, source: str) -> date:
    async with connection.cursor(row_factory=dict_row) as cursor:
        # Serialize concurrent requests for the same failed attempt across API replicas.
        await cursor.execute(
            "select job_id from collection_runs where job_id = %s for update", (previous_id,)
        )
        if await cursor.fetchone() is None:
            raise UnknownCollectionRunError
        statement = (
            RUNS.where(RUN_SELECT.c.id == previous_id)
            .params(cutoff=datetime.now(UTC) - HEARTBEAT_LIMIT)
            .compile(dialect=postgresql.dialect())
        )
        await cursor.execute(str(statement).encode(), statement.params)
        previous = CollectionRun.model_validate(await cursor.fetchone())
    if previous.source != source:
        raise CollectionConflictError("This run belongs to a different source")
    if previous.retried or previous.status not in {"failed", "stalled", "aborted"}:
        raise CollectionConflictError("This run cannot be retried")
    if previous.status == "stalled" and not await retire_stalled_collection(
        connection, previous_id, datetime.now(UTC) - HEARTBEAT_LIMIT
    ):
        raise CollectionConflictError(
            "The previous collection still holds its execution lock or is active"
        )
    return previous.snapshot_day


async def retire_stalled_collection(
    connection: AsyncConnection, job_id: int, cutoff: datetime
) -> bool:
    # The caller locks the collection run row first, serializing recovery and manual retries.
    cursor = await connection.execute(
        "select pg_try_advisory_xact_lock(%s)", (EXECUTION_LOCK_BASE - job_id,)
    )
    locked = await cursor.fetchone()
    if locked is None or not locked[0]:
        return False

    # Lock the heartbeat before the job, matching Procrastinate's worker-pruning order.
    # This excludes a returning worker that updates its heartbeat during recovery.
    cursor = await connection.execute(
        """
        select w.last_heartbeat
          from procrastinate_workers w
          join procrastinate_jobs j on j.worker_id = w.id
         where j.id = %s
         for update of w
        """,
        (job_id,),
    )
    heartbeat = await cursor.fetchone()
    if heartbeat is not None and heartbeat[0] >= cutoff:
        return False

    cursor = await connection.execute(
        "select 1 from procrastinate_jobs where id = %s and status = 'doing' for update",
        (job_id,),
    )
    if await cursor.fetchone() is None:
        return False

    await connection.execute("select procrastinate_finish_job_v1(%s, 'failed', false)", (job_id,))
    await record_failure(connection, job_id, "Worker lost before collection finished")
    return True


async def recover_stalled_collections(connector: PsycopgConnector) -> list[int]:
    cutoff = datetime.now(UTC) - HEARTBEAT_LIMIT
    async with connector.pool.connection() as connection, connection.transaction():
        cursor = await connection.execute(
            """
            select r.job_id
              from collection_runs r
              join procrastinate_jobs j on j.id = r.job_id
              left join procrastinate_workers w on w.id = j.worker_id
             where j.status = 'doing' and j.queue_name = %s and j.task_name = %s
               and (w.last_heartbeat is null or w.last_heartbeat < %s)
             for update of r skip locked
            """,
            (QUEUE, TASK, cutoff),
        )
        return [
            job_id
            for (job_id,) in await cursor.fetchall()
            if await retire_stalled_collection(connection, job_id, cutoff)
        ]


async def enqueue_collection(
    queue: App,
    connector: PsycopgConnector,
    source: str,
    actor: str,
    previous_id: int | None,
) -> int:
    try:
        async with connector.pool.connection() as connection, connection.transaction():
            snapshot_day = (
                await prepare_retry(connection, previous_id, source)
                if previous_id is not None
                else datetime.now(UTC).date()
            )
            job_id = await queue.configure_task(
                TASK,
                queue=QUEUE,
                lock=QUEUE,
                queueing_lock=f"bronze:{source}",
                connection=connection,
            ).defer_async(source=source, snapshot_day=snapshot_day.isoformat())
            await connection.execute(
                """
                insert into collection_runs (job_id, source, snapshot_day, requested_by, retry_of)
                values (%s, %s, %s, %s, %s)
                """,
                (job_id, source, snapshot_day, actor, previous_id),
            )
    except exceptions.AlreadyEnqueued as exc:
        raise CollectionConflictError("A collection for this source is already active") from exc
    except exceptions.UniqueViolation as exc:
        if exc.constraint_name != "collection_jobs_active_idx":
            raise
        raise CollectionConflictError("A collection for this source is already active") from exc
    return job_id


@asynccontextmanager
async def collection_execution(
    connector: PsycopgConnector, job_id: int
) -> AsyncGenerator[AsyncConnection | None]:
    async with connector.pool.connection() as connection:
        await connection.set_autocommit(True)
        try:
            cursor = await connection.execute(
                "select pg_advisory_lock(%s)", (EXECUTION_LOCK_BASE - job_id,)
            )
            await cursor.close()
            cursor = await connection.execute(
                "select 1 from procrastinate_jobs where id = %s and status = 'doing'", (job_id,)
            )
            yield connection if await cursor.fetchone() else None
        finally:
            if not connection.closed and not connection.broken:
                await connection.execute(
                    "select pg_advisory_unlock(%s)", (EXECUTION_LOCK_BASE - job_id,)
                )
                await connection.set_autocommit(False)


async def record_progress(
    connection: AsyncConnection,
    job_id: int,
    completed: int,
    total: int | None,
    manifest: str | None,
) -> None:
    await connection.execute(
        """
        update collection_runs
           set completed_files = %s, total_files = %s, manifest_run = %s
         where job_id = %s
        """,
        (completed, total, manifest, job_id),
    )


async def record_failure(connection: AsyncConnection, job_id: int, message: str) -> None:
    await connection.execute(
        "update collection_runs set failure = %s where job_id = %s", (message, job_id)
    )
