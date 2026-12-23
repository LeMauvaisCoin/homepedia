import asyncio
import json
import sys
from contextlib import suppress
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from procrastinate import PsycopgConnector
from psycopg import AsyncConnection
from psycopg_pool import PoolTimeout

from homepedia_api import collection_worker
from homepedia_api.auth import Principal, get_current_user
from homepedia_api.collection_models import CollectionRun, RunQuery
from homepedia_api.main import create_app
from homepedia_api.repositories.collection_queue import (
    QUEUE,
    CollectionConflictError,
    collection_execution,
    collection_update,
    enqueue_collection,
    make_queue,
    record_progress,
)
from homepedia_api.routes import admin_collection
from homepedia_api.settings import get_settings

PREFIX = "/v1/admin/collection"


def test_recovery_retries_a_pool_timeout_without_stopping_the_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, connector = make_queue("postgresql://localhost/homepedia")
    recover = AsyncMock(side_effect=[PoolTimeout(), asyncio.CancelledError()])
    monkeypatch.setattr(collection_worker, "recover_collections", recover)
    monkeypatch.setattr(collection_worker, "RECOVERY_INTERVAL", 0)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(collection_worker.poll_collection_recovery(connector))

    assert recover.await_count == 2


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "sources"),
        ("GET", "runs"),
        ("GET", "events"),
        ("GET", "manifests"),
        ("GET", "rejections"),
        ("GET", "publications"),
        ("POST", "runs"),
    ],
)
def test_all_collection_routes_require_an_administrator(method: str, path: str) -> None:
    app = create_app()
    client = TestClient(app)
    assert client.request(method, f"{PREFIX}/{path}").status_code == 401

    app.dependency_overrides[get_current_user] = lambda: Principal("user_reader", is_admin=False)
    assert client.request(method, f"{PREFIX}/{path}").status_code == 403


def test_collection_rejects_unknown_sources_and_arbitrary_arguments() -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Principal("user_admin", is_admin=True)
    app.dependency_overrides[admin_collection.get_queue] = lambda: None
    client = TestClient(app)

    assert client.post(f"{PREFIX}/runs", json={"source": "not-a-source"}).status_code == 404
    response = client.post(f"{PREFIX}/runs", json={"source": "dvf", "command": "ls"})
    assert response.status_code == 422


@pytest.mark.integration
def test_collection_stream_stops_when_the_session_expires(monkeypatch: pytest.MonkeyPatch) -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Principal("user_admin", is_admin=True)

    async def expired(_request: Request) -> Principal:
        raise HTTPException(401, "Session expired")

    monkeypatch.setattr(admin_collection, "authenticate_request", expired)

    with (
        TestClient(app) as client,
        client.stream("GET", f"{PREFIX}/events") as response,
    ):
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        frames = [line for line in response.iter_lines() if line.startswith("data: ")]
        assert len(frames) == 1
        assert "available" in json.loads(frames[0].removeprefix("data: "))["worker"]


async def find_run(connector: PsycopgConnector, job_id: int) -> CollectionRun:
    update = await collection_update(connector, RunQuery())
    return next(run for run in update.runs if run.id == job_id)


@pytest.mark.integration
def test_worker_progress_failure_and_audited_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        entered = asyncio.Event()
        release = asyncio.Event()
        job_ids: list[int] = []
        snapshots: list[str] = []
        manifest = "20261201T120000.123456Z"

        async def fake_collect(
            connection: AsyncConnection, job_id: int, source: str, day: str
        ) -> int:
            assert source == "dvf"
            snapshots.append(day)
            if len(snapshots) == 1:
                await record_progress(connection, job_id, 1, 2, None)
                entered.set()
                await release.wait()
                await record_progress(connection, job_id, 2, 2, manifest)
                return 1
            await record_progress(connection, job_id, 2, 2, manifest)
            return 0

        monkeypatch.setattr(collection_worker, "collect_in_process", fake_collect)
        database_url = str(get_settings().database_url.get_secret_value())
        queue, connector = make_queue(database_url)
        async with queue.open_async():
            try:
                assert not (await collection_update(connector, RunQuery())).worker.available
                results = await asyncio.gather(
                    *(
                        enqueue_collection(queue, connector, "dvf", "user_admin_1", None)
                        for _ in range(2)
                    ),
                    return_exceptions=True,
                )
                job_ids.extend(result for result in results if isinstance(result, int))
                assert len(job_ids) == 1
                assert any(isinstance(result, CollectionConflictError) for result in results)
                first = job_ids[0]
                assert (await find_run(connector, first)).status == "todo"

                async with asyncio.TaskGroup() as group:
                    group.create_task(collection_worker.run_worker(database_url, wait=False))
                    async with asyncio.timeout(10):
                        await entered.wait()
                    current = await collection_update(connector, RunQuery())
                    assert current.worker.available
                    running = next(run for run in current.runs if run.id == first)
                    assert running.status == "doing"
                    assert running.started_at is not None
                    assert running.completed_files == 1
                    assert running.total_files == 2

                    with pytest.raises(CollectionConflictError, match="already active"):
                        await enqueue_collection(queue, connector, "dvf", "user_admin_2", None)
                    release.set()

                failed = await find_run(connector, first)
                assert failed.status == "failed"
                assert failed.manifest_run == manifest
                assert failed.failure is not None
                assert failed.finished_at is not None

                retries = await asyncio.gather(
                    *(
                        enqueue_collection(queue, connector, "dvf", "user_admin_2", first)
                        for _ in range(2)
                    ),
                    return_exceptions=True,
                )
                job_ids.extend(result for result in retries if isinstance(result, int))
                assert len(job_ids) == 2
                assert any(isinstance(result, CollectionConflictError) for result in retries)
                await collection_worker.run_worker(database_url, wait=False)

                retry = await find_run(connector, job_ids[1])
                assert retry.status == "succeeded"
                assert retry.retry_of == first
                assert retry.requested_by == "user_admin_2"
                assert retry.snapshot_day == failed.snapshot_day
                assert snapshots == [retry.snapshot_day.isoformat()] * 2
                page = await collection_update(
                    connector, RunQuery(q="DVF", sort="requested_at", order="asc")
                )
                matching = [run.id for run in page.runs if run.id in job_ids]
                assert matching == job_ids
                tied = await collection_update(
                    connector, RunQuery(q="dvf", sort="completed_files", order="asc")
                )
                assert [run.id for run in tied.runs if run.id in job_ids] == job_ids[::-1]
                assert not (await collection_update(connector, RunQuery(q="dvf%"))).runs
                by_id = await collection_update(connector, RunQuery(q=f"#{retry.id}", limit=1))
                assert by_id.runs == [retry]
                assert (await find_run(connector, first)).retried
                assert not (await collection_update(connector, RunQuery())).worker.available
            finally:
                async with connector.pool.connection() as connection:
                    await connection.execute(
                        "delete from collection_runs where job_id = any(%s)", (job_ids,)
                    )
                    await connection.execute(
                        "delete from procrastinate_jobs where id = any(%s)", (job_ids,)
                    )

    asyncio.run(scenario())


@pytest.mark.integration
def test_stalled_collection_can_only_be_replaced_after_it_releases_its_lock() -> None:
    async def scenario() -> None:
        database_url = str(get_settings().database_url.get_secret_value())
        queue, connector = make_queue(database_url)
        async with queue.open_async():
            first = await enqueue_collection(queue, connector, "dvf", "user_admin", None)
            job_ids = [first]
            worker_id = await queue.job_manager.register_worker()
            try:
                job = await queue.job_manager.fetch_job(queues=[QUEUE], worker_id=worker_id)
                assert job is not None and job.id == first
                async with connector.pool.connection() as connection:
                    await connection.execute(
                        "update procrastinate_workers set last_heartbeat = %s where id = %s",
                        (datetime.fromisoformat("2026-01-01T00:00:00+00:00"), worker_id),
                    )

                assert (await find_run(connector, first)).status == "stalled"
                async with collection_execution(connector, first):
                    with pytest.raises(CollectionConflictError, match="execution lock"):
                        await enqueue_collection(queue, connector, "dvf", "user_admin", first)

                retry = await enqueue_collection(queue, connector, "dvf", "user_admin", first)
                job_ids.append(retry)
                assert (await find_run(connector, first)).status == "failed"
                assert (await find_run(connector, retry)).retry_of == first
                async with collection_execution(connector, first) as connection:
                    assert connection is None
            finally:
                async with connector.pool.connection() as connection:
                    await connection.execute(
                        "delete from collection_runs where job_id = any(%s)", (job_ids,)
                    )
                    await connection.execute(
                        "delete from procrastinate_jobs where id = any(%s)", (job_ids,)
                    )
                await queue.job_manager.unregister_worker(worker_id)

    asyncio.run(scenario())


@pytest.mark.integration
def test_replacement_worker_recovers_a_killed_worker_and_processes_the_next_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def scenario() -> None:
        database_url = str(get_settings().database_url.get_secret_value())
        queue, connector = make_queue(database_url)
        manifest = "20261201T120000.123456Z"

        async def collect_next(
            connection: AsyncConnection, job_id: int, source: str, day: str
        ) -> int:
            assert source == "dpe"
            await record_progress(connection, job_id, 2, 2, manifest)
            return 0

        recovery_checked = asyncio.Event()
        recover = collection_worker.recover_stalled_collections

        async def signal_recovery(connector: PsycopgConnector) -> list[int]:
            result = await recover(connector)
            recovery_checked.set()
            return result

        monkeypatch.setattr(collection_worker, "collect_in_process", collect_next)
        monkeypatch.setattr(collection_worker, "RECOVERY_INTERVAL", 0.05)
        monkeypatch.setattr(collection_worker, "recover_stalled_collections", signal_recovery)

        async with queue.open_async():
            first = await enqueue_collection(queue, connector, "dvf", "user_admin_1", None)
            next_job = await enqueue_collection(queue, connector, "dpe", "user_admin_1", None)
            job_ids = [first, next_job]
            worker_id = None
            predecessor = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                """
import asyncio
from homepedia_api import collection_worker
from homepedia_api.collection_models import RunQuery
from homepedia_api.settings import get_settings

async def hold_lock(connection, job_id, source, day):
    await collection_worker.record_progress(connection, job_id, 1, 2, None)
    print("collecting", flush=True)
    await asyncio.Event().wait()

collection_worker.collect_in_process = hold_lock
asyncio.run(collection_worker.run_worker(str(get_settings().database_url.get_secret_value())))
                """,
                stdout=asyncio.subprocess.PIPE,
            )

            try:
                assert predecessor.stdout is not None
                async with asyncio.timeout(10):
                    assert await predecessor.stdout.readline() == b"collecting\n"
                assert (await find_run(connector, first)).status == "doing"
                assert (await find_run(connector, next_job)).status == "todo"

                async with connector.pool.connection() as connection:
                    cursor = await connection.execute(
                        "select worker_id from procrastinate_jobs where id = %s", (first,)
                    )
                    worker = await cursor.fetchone()
                    assert worker is not None
                    worker_id = worker[0]

                replacement = asyncio.create_task(collection_worker.run_worker(database_url))
                try:
                    async with asyncio.timeout(10):
                        await recovery_checked.wait()
                    assert (await find_run(connector, first)).status == "doing"

                    async with connector.pool.connection() as connection:
                        await connection.execute(
                            """
                            update procrastinate_workers
                               set last_heartbeat = now() - interval '5 minutes'
                             where id = %s
                            """,
                            (worker_id,),
                        )
                    recovery_checked.clear()
                    async with asyncio.timeout(10):
                        await recovery_checked.wait()
                    assert (await find_run(connector, first)).status == "stalled"
                    assert (await find_run(connector, next_job)).status == "todo"

                    predecessor.kill()
                    await predecessor.wait()
                    async with asyncio.timeout(10):
                        while True:
                            status = (await find_run(connector, next_job)).status
                            if status == "succeeded":
                                break
                            assert status in {"todo", "doing"}
                            await asyncio.sleep(0.05)
                finally:
                    replacement.cancel()
                    with suppress(asyncio.CancelledError):
                        await replacement

                failed = await find_run(connector, first)
                assert failed.status == "failed"
                assert failed.completed_files == 1
                assert failed.finished_at is not None
                assert failed.failure == "Worker lost before collection finished"

                retried = await enqueue_collection(queue, connector, "dvf", "user_admin_2", first)
                job_ids.append(retried)
                retry = await find_run(connector, retried)
                assert retry.retry_of == first
                assert retry.requested_by == "user_admin_2"
                assert retry.snapshot_day == failed.snapshot_day
            finally:
                if predecessor.returncode is None:
                    predecessor.kill()
                    await predecessor.wait()
                async with connector.pool.connection() as connection:
                    await connection.execute(
                        "delete from collection_runs where job_id = any(%s)", (job_ids,)
                    )
                    await connection.execute(
                        "delete from procrastinate_jobs where id = any(%s)", (job_ids,)
                    )
                if worker_id is not None:
                    await queue.job_manager.unregister_worker(worker_id)

    asyncio.run(scenario())


@pytest.mark.parametrize("endpoint", ["runs", "manifests", "rejections"])
def test_collection_tables_reject_invalid_sort_keys_and_directions(endpoint: str) -> None:
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: Principal("user_admin", is_admin=True)
    app.dependency_overrides[admin_collection.get_queue] = lambda: None
    app.dependency_overrides[admin_collection.get_mongo] = lambda: None
    client = TestClient(app)
    for params in ({"sort": "unknown"}, {"order": "invalid"}, {"q": "x" * 101}):
        assert client.get(f"{PREFIX}/{endpoint}", params=params).status_code == 422


@pytest.mark.parametrize(
    ("endpoint", "collection", "key", "filters"),
    [
        ("manifests", "manifests", "title", {"run": "run1"}),
        ("rejections", "rejects", "mutations", {"dataset": "dvf"}),
    ],
)
def test_metadata_filters_are_literal_and_applied_before_pagination(
    endpoint: str, collection: str, key: str, filters: dict[str, str]
) -> None:
    app = create_app()
    mongo = MagicMock()
    app.dependency_overrides[get_current_user] = lambda: Principal("user_admin", is_admin=True)
    app.dependency_overrides[admin_collection.get_mongo] = lambda: mongo
    store = mongo["homepedia"][collection]
    store.count_documents = AsyncMock(return_value=25)
    cursor = store.find.return_value
    cursor.sort.return_value = cursor
    cursor.skip.return_value = cursor
    cursor.limit.return_value = cursor
    cursor.to_list = AsyncMock(return_value=[])
    params = {**filters, "q": "a.b", "sort": key, "order": "asc", "offset": "20"}
    response = TestClient(app).get(f"{PREFIX}/{endpoint}", params=params)
    assert response.status_code == 200
    assert response.json()["total"] == 25
    criteria = store.find.call_args.args[0]
    assert filters.items() <= criteria.items()
    pattern = {"$regex": r"a\.b", "$options": "i"}
    if endpoint == "manifests":
        assert criteria["$or"] == [{"title": pattern}, {"key": pattern}]
    else:
        assert criteria["$and"] == [{"dataset": pattern}]
    store.count_documents.assert_awaited_once_with(criteria)
    cursor.sort.assert_called_once_with([(key, 1), ("_id", -1)])
    cursor.skip.assert_called_once_with(20)
    cursor.limit.assert_called_once_with(20)
