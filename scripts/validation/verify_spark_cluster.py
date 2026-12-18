# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""LEM-80: compare Spark Docker Parquet outputs against DuckDB and read Spark History metrics.

Run with:
    uv run scripts/validation/verify_spark_cluster.py <dvf.csv.gz> <parquet_dir> [<parquet_dir> ...]
"""

import http.client
import json
import sys
import time
from pathlib import Path
from typing import TypedDict

import duckdb

MIN_PRICE_M2 = 100
MAX_PRICE_M2 = 50_000
MEDIAN_TOLERANCE = 1e-6


class DuckDBReport(TypedDict):
    duckdb_seconds: float
    expected_rows: int
    comparisons: dict[str, dict[str, int | float]]


# Same rules as `price_per_m2` in scripts/exploration/databricks_trial_job.py.
EXPECTED = """
WITH sales AS (
    SELECT * FROM read_csv($files, header = true, all_varchar = true, quote = '"', escape = '"',
        union_by_name = true)
    WHERE nature_mutation = 'Vente' AND CAST(valeur_fonciere AS DOUBLE) > 0
),
dwellings AS (
    SELECT DISTINCT id_mutation, id_parcelle, lot1_numero, code_type_local, type_local,
        CAST(surface_reelle_bati AS DOUBLE) AS surface
    FROM sales WHERE code_type_local IN ('1', '2')
),
mutations AS (
    SELECT id_mutation, any_value(date_mutation) AS date_mutation,
        any_value(CAST(valeur_fonciere AS DOUBLE)) AS price,
        count(DISTINCT code_commune) AS communes, any_value(code_commune) AS code_commune,
        count(*) FILTER (WHERE code_type_local = '4') AS commercial_rows
    FROM sales GROUP BY id_mutation
),
per_mutation AS (
    SELECT id_mutation, count(*) AS dwellings, any_value(type_local) AS type_local,
        sum(surface) AS surface
    FROM dwellings GROUP BY id_mutation
),
simple AS (
    SELECT *, price / surface AS price_m2 FROM mutations JOIN per_mutation USING (id_mutation)
    WHERE dwellings = 1 AND communes = 1 AND commercial_rows = 0 AND surface > 0
)
SELECT code_commune, substr(date_mutation, 1, 4) AS year, type_local,
    count(*) AS sales, quantile_cont(price_m2, 0.5) AS median_price_m2
FROM simple WHERE price_m2 BETWEEN $min_price AND $max_price
GROUP BY ALL
"""


def fetch_json(host: str, port: int, path: str) -> object | None:
    """GET JSON from a local Spark Master or History Server endpoint."""
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", path)
        resp = conn.getresponse()
        if resp.status != 200:
            return None
        return json.loads(resp.read().decode("utf-8"))
    except (OSError, http.client.HTTPException, ValueError):
        return None
    finally:
        conn.close()


def compare_outputs(dvf_path: Path, parquet_dirs: list[Path]) -> DuckDBReport:
    """Compute DuckDB reference once and compare each Spark Parquet directory against it."""
    db = duckdb.connect()
    started = time.monotonic()
    db.execute(
        "CREATE TABLE expected AS " + EXPECTED,
        {"files": [str(dvf_path)], "min_price": MIN_PRICE_M2, "max_price": MAX_PRICE_M2},
    )
    duckdb_s = time.monotonic() - started
    expected_count = db.execute("SELECT count(*) FROM expected").fetchone()

    comparisons: dict[str, dict[str, int | float]] = {}
    for out_dir in parquet_dirs:
        db.execute("DROP TABLE IF EXISTS actual")
        db.execute(
            "CREATE TABLE actual AS SELECT * FROM read_parquet($glob)",
            {"glob": str(out_dir / "*.parquet")},
        )
        row = db.execute("""
            SELECT
                (SELECT count(*) FROM expected),
                (SELECT count(*) FROM actual),
                count(*) FILTER (WHERE e.sales IS NULL OR a.sales IS NULL),
                count(*) FILTER (WHERE e.sales <> a.sales),
                coalesce(max(abs(e.median_price_m2 - a.median_price_m2)), 0),
                (SELECT count(*) FROM actual WHERE typeof(code_commune) <> 'VARCHAR'
                    OR code_commune NOT SIMILAR TO '[0-9][0-9AB][0-9]{3}')
            FROM expected e FULL JOIN actual a USING (code_commune, year, type_local)
        """).fetchone()
        names = ["expected", "actual", "missing", "sales_diff", "max_median_diff", "bad_codes"]
        comparisons[out_dir.name] = dict(zip(names, row or (), strict=True))

    return {
        "duckdb_seconds": round(duckdb_s, 2),
        "expected_rows": expected_count[0] if expected_count else 0,
        "comparisons": comparisons,
    }


def history_executors() -> list[dict[str, object]]:
    """Read per-executor task counts from the local Spark History Server (port 18080)."""
    apps = fetch_json("127.0.0.1", 18080, "/api/v1/applications")
    if not isinstance(apps, list) or not apps:
        return []
    summaries: list[dict[str, object]] = []
    for app in apps:
        if not isinstance(app, dict):
            continue
        app_id = str(app.get("id", ""))
        execs = fetch_json("127.0.0.1", 18080, f"/api/v1/applications/{app_id}/allexecutors")
        if not isinstance(execs, list):
            continue
        summaries.append(
            {
                "app_id": app_id,
                "name": app.get("name"),
                "executors": [
                    {
                        "id": e.get("id"),
                        "hostPort": e.get("hostPort"),
                        "totalCores": e.get("totalCores"),
                        "completedTasks": e.get("completedTasks"),
                        "failedTasks": e.get("failedTasks"),
                        "totalDurationMs": e.get("totalDuration"),
                        "totalInputBytes": e.get("totalInputBytes"),
                        "totalShuffleRead": e.get("totalShuffleRead"),
                        "totalShuffleWrite": e.get("totalShuffleWrite"),
                    }
                    for e in execs
                    if isinstance(e, dict)
                ],
            }
        )
    return summaries


def has_differences(comparisons: dict[str, dict[str, int | float]]) -> bool:
    """Return True if any Parquet output diverges from the DuckDB reference."""
    return any(
        comp["missing"] > 0
        or comp["sales_diff"] > 0
        or comp["bad_codes"] > 0
        or comp["max_median_diff"] > MEDIAN_TOLERANCE
        for comp in comparisons.values()
    )


def main() -> None:
    if len(sys.argv) < 3:
        sys.stderr.write(
            "Usage: verify_spark_cluster.py <dvf.csv.gz> <parquet_dir> [<parquet_dir> ...]\n"
        )
        raise SystemExit(2)
    dvf_path = Path(sys.argv[1])
    parquet_dirs = [Path(arg) for arg in sys.argv[2:]]
    duckdb_report = compare_outputs(dvf_path, parquet_dirs)
    result = {
        "duckdb": duckdb_report,
        "history": history_executors(),
    }
    sys.stdout.write(json.dumps(result, indent=2) + "\n")
    if has_differences(duckdb_report["comparisons"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
