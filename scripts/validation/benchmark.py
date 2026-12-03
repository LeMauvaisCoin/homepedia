"""Measure the local API against the seed and rollback-only synthetic sales."""

import argparse
import csv
import os
import sys
import tracemalloc
from collections.abc import AsyncGenerator, AsyncIterator, Callable
from io import StringIO
from pathlib import Path
from statistics import median
from time import perf_counter, process_time

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from homepedia_api.auth import Principal, get_current_user
from homepedia_api.db import create_database_engine, get_connection
from homepedia_api.main import create_app
from homepedia_api.settings import get_settings

_ROOT = Path(__file__).resolve().parents[2]
_CODES = ["01053", "69123", "38185", "74010"]


async def seed_sales(connection: AsyncConnection) -> None:
    if await connection.scalar(text("select count(*) from public.territories")) != 12:
        raise RuntimeError("Run this benchmark against the local twelve-commune seed.")
    if await connection.scalar(text("select count(*) from public.publications")):
        raise RuntimeError("The benchmark requires the seed without sales publications.")

    await connection.execute(
        text("""
        insert into public.publications (id, scope, geography_version, status, published_at)
        overriding system value
        values (-1, 'sales', 'cog-2025', 'published', '2026-12-01')
    """)
    )
    await connection.execute(
        text("""
        insert into public.datasets (id, source_code, version, collected_at, bronze_prefix)
        overriding system value
        values (-1, 'dvf', 'synthetic', '2026-12-01', 'benchmark')
    """)
    )
    await connection.execute(
        text("""
        insert into public.publication_datasets (publication_id, dataset_id) values (-1, -1)
    """)
    )


async def add_territories(connection: AsyncConnection, first: int, last: int) -> None:
    await connection.execute(
        text("""
            insert into public.territories
                (code, level, name, department_code, region_code, population, centroid)
            select 'B' || lpad(i::text, 4, '0'), 'commune', 'Benchmark ' || i, '01', '84',
                i * 19, extensions.st_setsrid(extensions.st_makepoint(
                    4 + (i % 40) / 40.0, 45 + (i % 60) / 60.0
                ), 4326)
            from generate_series(cast(:first as integer), cast(:last as integer)) as i
        """),
        {"first": first, "last": last},
    )


async def add_observations(connection: AsyncConnection) -> None:
    await connection.execute(
        text("""
        insert into public.sales_indicators
            (publication_id, geography_version, level, code, year,
             dwelling_type, sale_type, sales_count, median_price_m2,
             q25_price_m2, q75_price_m2, median_price, median_surface)
        select -1, t.geography_version, t.level, t.code, y.year,
            dwelling_type, sale_type, 999, 5400.25, 4200, 6000, 310000, 64
        from public.territories as t
        cross join generate_series(2021, 2025) as y(year)
        cross join (values ('Appartement'), ('Maison')) as d(dwelling_type)
        cross join (values ('Vente'), ('VEFA')) as s(sale_type)
        on conflict do nothing
    """)
    )


def measure(volume: int, label: str, operation: Callable[[], int], runs: int) -> None:
    payload = operation()
    wall_times: list[float] = []
    cpu_times: list[float] = []
    for _ in range(runs):
        wall_start, cpu_start = perf_counter(), process_time()
        operation()
        wall_times.append((perf_counter() - wall_start) * 1000)
        cpu_times.append((process_time() - cpu_start) * 1000)

    tracemalloc.start()
    try:
        operation()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    sys.stdout.write(
        f"| {volume} | {label} | {payload} | {median(wall_times):.1f} | "
        f"{max(wall_times):.1f} | {median(cpu_times):.1f} | {peak / 1024:.0f} |\n"
    )


def verify(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def measure_routes(client: TestClient, volume: int, runs: int) -> None:
    def selection() -> int:
        response = client.get(
            "/v1/territories",
            params={
                "level": "commune",
                "region_code": "84",
                "sort": "population",
                "order": "desc",
                "limit": 20,
                "offset": volume // 2,
            },
        )
        response.raise_for_status()
        verify(response.json()["total"] == volume, "Incorrect territory total.")
        return len(response.content)

    def comparison() -> int:
        response = client.get("/v1/comparison", params={"codes": _CODES, "year": 2025})
        response.raise_for_status()
        rows = response.json()["items"]
        verify([row["territory"]["code"] for row in rows] == _CODES, "Comparison codes changed.")
        verify(
            all(row["observation"]["median_price_m2"] == 5400.25 for row in rows),
            "Comparison prices changed.",
        )
        return len(response.content)

    def map_payload() -> int:
        points = client.get("/v1/territories", params={"level": "commune", "limit": 100})
        points.raise_for_status()
        rows = points.json()["items"]
        observations = client.get(
            "/v1/indicators",
            params={
                "level": "commune",
                "codes": [row["code"] for row in rows],
                "year": 2025,
                "dwelling_type": "Appartement",
                "sale_type": "Vente",
                "limit": 100,
            },
        )
        observations.raise_for_status()
        data = observations.json()
        verify(
            {row["code"] for row in data["items"]} == {row["code"] for row in rows},
            "Map and publication codes differ.",
        )
        verify(
            all(
                row["geography_version"] == data["publication"]["geography_version"] for row in rows
            ),
            "Map and publication vintages differ.",
        )
        return len(points.content) + len(observations.content)

    def export() -> int:
        response = client.get("/v1/exports/territories", params={"region_code": "84", "year": 2025})
        response.raise_for_status()
        rows = list(csv.DictReader(StringIO(response.text)))
        verify(len(rows) == volume, "Export truncated the selection.")
        lyon = next(row for row in rows if row["code_insee"] == "69123")
        verify(lyon["prix_median_eur_m2"] == "5400.25", "CSV and comparison prices differ.")
        verify(lyon["sources_versions"] == "dvf:synthetic", "CSV provenance changed.")
        return len(response.content)

    comparison_csv = client.get("/v1/exports/comparison", params={"codes": _CODES, "year": 2025})
    comparison_csv.raise_for_status()
    comparison_rows = list(csv.DictReader(StringIO(comparison_csv.text)))
    verify(
        [row["code_insee"] for row in comparison_rows] == _CODES,
        "Comparison CSV did not retain the selected codes in order.",
    )
    verify(
        all(row["prix_median_eur_m2"] == "5400.25" for row in comparison_rows),
        "Comparison CSV prices differ from the API.",
    )

    for label, fn in (
        ("Sélection triée", selection),
        ("Comparaison", comparison),
        ("Carte", map_payload),
        ("CSV complet", export),
    ):
        measure(volume, label, fn, runs)


async def open_connection() -> AsyncGenerator[AsyncConnection]:
    engine = create_database_engine(get_settings().sqlalchemy_url)
    try:
        async with engine.connect() as connection, connection.begin() as transaction:
            try:
                await seed_sales(connection)
                yield connection
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=15)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be greater than zero")

    os.chdir(_ROOT / "apps/api")
    settings = get_settings()
    if settings.environment != "local" or settings.sqlalchemy_url.host not in (
        "127.0.0.1",
        "localhost",
        "::1",
    ):
        raise RuntimeError("The benchmark requires a local database on a loopback address.")

    app = create_app()
    benchmark_connection = open_connection()

    async def override_connection() -> AsyncIterator[AsyncConnection]:
        yield connection

    app.dependency_overrides[get_connection] = override_connection
    app.dependency_overrides[get_current_user] = lambda: Principal(
        subject="benchmark", is_admin=False
    )
    sys.stdout.write(f"Python process: {os.cpu_count()} logical CPUs visible\n")
    sys.stdout.write(
        "| Communes | Requête | Octets | Médiane (ms) | Max (ms) | CPU (ms) | Pic Python (Kio) |\n"
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: |\n"
    )
    with TestClient(app) as client:
        portal = client.portal
        if portal is None:
            raise RuntimeError("The test client did not start its event loop.")
        connection = portal.call(anext, benchmark_connection)
        try:
            previous = 12
            for volume in (12, 1000, 5000):
                if volume > previous:
                    portal.call(add_territories, connection, previous - 11, volume - 12)
                portal.call(add_observations, connection)
                measure_routes(client, volume, args.runs)
                previous = volume
            portal.call(add_territories, connection, 4989, 4989)
            cap = client.get("/v1/exports/territories", params={"region_code": "84"})
            verify(cap.status_code == 413, "The export did not reject 5,001 communes.")
        finally:
            portal.call(benchmark_connection.aclose)


if __name__ == "__main__":
    main()
