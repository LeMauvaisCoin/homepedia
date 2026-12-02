"""Dedicated Procrastinate process. Run from the repository with uv."""

import asyncio
import logging
import os
import signal
import sys
from contextlib import suppress

from procrastinate import JobContext, PsycopgConnector
from psycopg import AsyncConnection, OperationalError
from pydantic import BaseModel

from homepedia_api.collection_catalogue import BRONZE_DIR, collection_sources
from homepedia_api.repositories.collection_queue import (
    HEARTBEAT_LIMIT,
    QUEUE,
    TASK,
    collection_execution,
    make_queue,
    record_failure,
    record_progress,
    recover_stalled_collections,
)
from homepedia_api.settings import get_settings

logger = logging.getLogger(__name__)
COLLECTION_TIMEOUT = 6 * 60 * 60
RECOVERY_INTERVAL = 10
REQUIRED_COLLECTOR_ENV = ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "MONGODB_URI")
CHILD_ENV = (*REQUIRED_COLLECTOR_ENV, "SSL_CERT_FILE")


class FileProgress(BaseModel):
    completed: int
    total: int
    manifest: str | None = None


async def check_execution_connection(connection: AsyncConnection) -> None:
    while True:
        await asyncio.sleep(5)
        async with asyncio.timeout(5):
            await connection.execute("select 1")


async def collect_in_process(
    connection: AsyncConnection, job_id: int, source: str, day: str
) -> int:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        str(BRONZE_DIR / "collect_job.py"),
        source,
        day,
        str(os.getpid()),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={key: os.environ[key] for key in CHILD_ENV if key in os.environ},
        start_new_session=True,
    )
    try:
        if process.stdout is None:
            raise RuntimeError("The collector did not open a progress stream")
        async with asyncio.TaskGroup() as group:
            watchdog = group.create_task(check_execution_connection(connection))
            async for line in process.stdout:
                progress = FileProgress.model_validate_json(line)
                await record_progress(
                    connection, job_id, progress.completed, progress.total, progress.manifest
                )
            exit_code = await process.wait()
            watchdog.cancel()
        return exit_code
    finally:
        if process.returncode is None:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            await process.wait()


async def recover_collections(connector: PsycopgConnector) -> None:
    for job_id in await recover_stalled_collections(connector):
        logger.warning("Retired collection job %s after its worker stopped", job_id)


async def poll_collection_recovery(connector: PsycopgConnector) -> None:
    while True:
        await asyncio.sleep(RECOVERY_INTERVAL)
        try:
            await recover_collections(connector)
        except OperationalError as error:
            logger.warning("Collection recovery will retry after %s", type(error).__name__)


async def run_worker(database_url: str, *, wait: bool = True) -> None:
    queue, connector = make_queue(database_url)

    @queue.task(name=TASK, queue=QUEUE, pass_context=True, retry=False)
    async def collect_bronze(context: JobContext, source: str, snapshot_day: str) -> None:
        job_id = context.job.id
        if job_id is None:
            raise RuntimeError("The collection job has no ID")
        async with collection_execution(connector, job_id) as connection:
            if connection is None:
                raise RuntimeError("The collection job is no longer active")
            try:
                if source not in collection_sources():
                    raise ValueError("The source is no longer in the collection catalogue")
                async with asyncio.timeout(COLLECTION_TIMEOUT):
                    exit_code = await collect_in_process(connection, job_id, source, snapshot_day)
            except TimeoutError:
                await record_failure(connection, job_id, "Collection exceeded its time limit")
                raise
            except Exception:
                if not connection.closed and not connection.broken:
                    await record_failure(connection, job_id, "Collection worker interrupted")
                raise
            if exit_code:
                failure = {
                    1: "Some source files failed. See the collection manifest.",
                    2: "Source is no longer in the collection catalogue.",
                    3: "The source did not return any files.",
                }.get(exit_code, "The collector stopped before it could finish.")
                await record_failure(connection, job_id, failure)
                raise RuntimeError(failure)

    async with queue.open_async():
        await recover_collections(connector)
        async with asyncio.TaskGroup() as group:
            recovery = group.create_task(poll_collection_recovery(connector))
            try:
                await queue.run_worker_async(
                    queues=[QUEUE],
                    concurrency=1,
                    wait=wait,
                    stalled_worker_timeout=HEARTBEAT_LIMIT.total_seconds(),
                )
            finally:
                recovery.cancel()


def main() -> None:
    missing = [key for key in REQUIRED_COLLECTOR_ENV if not os.environ.get(key)]
    if missing:
        raise SystemExit(f"Missing collection worker environment variables: {', '.join(missing)}")
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run_worker(str(get_settings().database_url.get_secret_value())))


if __name__ == "__main__":
    main()
