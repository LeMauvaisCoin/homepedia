# /// script
# requires-python = ">=3.13"
# dependencies = ["databricks-sdk==0.171.0", "duckdb==1.4.2"]
# ///
"""LEM-13: run the DVF price per m² job on Databricks serverless and check it.

Run with `uv run scripts/exploration/databricks_trial.py <tier>`, tier `s`, `m` or `l`.
Needs a Databricks profile in `~/.databrickscfg`, `homepedia` by default or
the one named by DATABRICKS_CONFIG_PROFILE (`databricks auth login`). Steps:

1. download DVF géolocalisée into `.cache/lem-13/` (ignored by Git);
2. upload it to the Unity Catalog volume `workspace.lem_13.data`;
3. upload `databricks_trial_job.py` and submit it as a one-time serverless job;
4. read the job report and the query history metrics of each Spark query;
5. download the Parquet output and compare it with DuckDB run locally on the
   same files.

Prints Markdown tables to stdout.
"""

import http.client
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from typing import Any

import duckdb
from databricks.sdk import WorkspaceClient
from databricks.sdk.service import compute, jobs, workspace

DVF = "https://files.data.gouv.fr/geo-dvf/latest/csv"
YEARS = ["2021", "2022", "2023", "2024", "2025"]
# s: four contrasted departments (rural Cantal, Corse-du-Sud, Rhône, Paris).
# m: one national year as a single gzip file, which Spark cannot split.
# l: every department file for five years, the national scope of LEM-21.
TIERS = {
    "s": [
        f"{year}/departements/{dep}.csv.gz" for year in YEARS for dep in ("15", "2A", "69", "75")
    ],
    "m": ["2025/full.csv.gz"],
}
ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache" / "lem-13"
JOB = Path(__file__).with_name("databricks_trial_job.py")
VOLUME = "/Volumes/workspace/lem_13/data"
PROBE_PARTITIONS = 32
MIN_PRICE_M2 = 100
MAX_PRICE_M2 = 50_000

# Same rules as `price_per_m2` in databricks_trial_job.py, written independently in SQL.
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


def fetch(url: str) -> http.client.HTTPResponse:
    """GET an HTTPS URL, following redirects. The caller reads and closes it."""
    for _ in range(5):
        parts = urllib.parse.urlsplit(url)
        connection = http.client.HTTPSConnection(parts.netloc, timeout=120)
        target = f"{parts.path}?{parts.query}" if parts.query else parts.path
        connection.request("GET", target, headers={"User-Agent": "homepedia-lem-13"})
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308):
            url = urllib.parse.urljoin(url, response.headers["Location"])
            connection.close()
            continue
        if response.status != 200:
            raise RuntimeError(f"GET {url}: HTTP {response.status}")
        return response
    raise RuntimeError(f"GET {url}: too many redirects")


def departments(year: str) -> list[str]:
    with fetch(f"{DVF}/{year}/departements/") as response:
        listing = response.read().decode()
    return sorted(set(re.findall(r"departements/(\w+)\.csv\.gz", listing)))


def tier_files(tier: str) -> list[str]:
    if tier == "l":
        return [f"{year}/departements/{dep}.csv.gz" for year in YEARS for dep in departments(year)]
    return TIERS[tier]


def download(files: list[str]) -> int:
    """Download missing files into the cache and return the total size in bytes."""
    for name in files:
        target = CACHE / "dvf" / name
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with fetch(f"{DVF}/{name}") as response, target.open("wb") as file:
                shutil.copyfileobj(response, file)
    return sum((CACHE / "dvf" / name).stat().st_size for name in files)


def upload(client: WorkspaceClient, tier: str, files: list[str]) -> float:
    """Copy the tier's files to the volume and return the elapsed seconds."""

    def send(name: str) -> None:
        with (CACHE / "dvf" / name).open("rb") as file:
            remote = f"{VOLUME}/raw/{tier}/{name.replace('/', '_')}"
            client.files.upload(remote, file, overwrite=True)

    started = time.time()
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(send, files))
    return time.time() - started


def submit(client: WorkspaceClient, tier: str) -> tuple[jobs.Run, dict[str, Any]]:
    """Run the job on serverless compute; return the run and the job report."""
    remote = f"/Workspace/Users/{client.current_user.me().user_name}/lem_13/databricks_trial_job.py"
    client.workspace.mkdirs(str(Path(remote).parent))
    client.workspace.upload(
        remote, JOB.read_bytes(), format=workspace.ImportFormat.RAW, overwrite=True
    )
    task = jobs.SubmitTask(
        task_key="dvf",
        environment_key="default",
        spark_python_task=jobs.SparkPythonTask(
            python_file=remote,
            parameters=[
                f"{VOLUME}/raw/{tier}/*.csv.gz",
                f"{VOLUME}/out/{tier}",
                str(PROBE_PARTITIONS),
            ],
        ),
    )
    environment = jobs.JobEnvironment(
        environment_key="default", spec=compute.Environment(environment_version="3")
    )
    run = client.jobs.submit(
        run_name=f"lem-13-{tier}", tasks=[task], environments=[environment]
    ).result(timeout=timedelta(minutes=60))
    logs = client.jobs.get_run_output(run.tasks[0].run_id).logs or ""
    line = next(line for line in logs.splitlines() if line.startswith("LEM13_REPORT "))
    return run, json.loads(line.removeprefix("LEM13_REPORT "))


def query_metrics(client: WorkspaceClient, task_run: int) -> list[dict[str, Any]]:
    """Query history entries of the job run, oldest first."""
    history = client.api_client.do(
        "GET",
        "/api/2.0/sql/history/queries",
        query={"max_results": 100, "include_metrics": "true"},
    )
    return sorted(
        (
            query
            for query in history.get("res", [])
            if query.get("query_source", {}).get("job_info", {}).get("job_task_run_id")
            == str(task_run)
        ),
        key=lambda query: query["query_start_time_ms"],
    )


def compare(client: WorkspaceClient, tier: str, files: list[str]) -> dict[str, int | float]:
    """Compare the Databricks Parquet output with DuckDB on the local files."""
    output = CACHE / "out" / tier
    shutil.rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)
    for entry in client.files.list_directory_contents(f"{VOLUME}/out/{tier}"):
        if entry.name and entry.path and entry.name.endswith(".parquet"):
            contents = client.files.download(entry.path).contents
            if contents:
                with contents, (output / entry.name).open("wb") as file:
                    shutil.copyfileobj(contents, file)
    paths = [str(CACHE / "dvf" / name) for name in files]
    db = duckdb.connect()
    db.execute(
        "CREATE TABLE expected AS " + EXPECTED,
        {"files": paths, "min_price": MIN_PRICE_M2, "max_price": MAX_PRICE_M2},
    )
    db.execute(
        "CREATE TABLE actual AS SELECT * FROM read_parquet($glob)",
        {"glob": str(output / "*.parquet")},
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
    return dict(zip(names, row or (), strict=True))


def main() -> None:
    tier = sys.argv[1] if len(sys.argv) > 1 else "s"
    client = WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "homepedia"))
    files = tier_files(tier)
    size = download(files)
    upload_s = upload(client, tier, files)
    run, report = submit(client, tier)
    task = (run.tasks or [jobs.RunTask(task_key="dvf")])[0]
    queries = query_metrics(client, task.run_id or 0)
    check = compare(client, tier, files)
    hosts = report.pop("hosts")

    out = [f"## Tier `{tier}`", ""]
    out.append(f"- Files: {len(files)}, {size / 1e6:.1f} MB gzip, upload {upload_s:.1f} s")
    details = run.status.termination_details if run.status else None
    state = details.code.value if details and details.code else "unknown"
    out.append(f"- Run {run.run_id}: {state}")
    out.append(
        f"- Setup {(task.setup_duration or 0) / 1000:.0f} s, execution "
        f"{(task.execution_duration or 0) / 1000:.0f} s, end-to-end "
        f"{((run.end_time or 0) - (run.start_time or 0)) / 1000:.0f} s"
    )
    out.append(f"- Report: `{json.dumps(report)}`")
    out.append(f"- Comparison with DuckDB: `{json.dumps(check)}`")
    out += ["", "| Query | Wall (s) | Task time (s) | Ratio | Tasks | Read rows | Read MB |"]
    out.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for query in queries:
        metrics = query.get("metrics", {})
        wall = metrics.get("execution_time_ms", 0) / 1000
        tasks = metrics.get("task_total_time_ms", 0) / 1000
        out.append(
            f"| `{query['query_text'][:50]}` | {wall:.1f} | {tasks:.1f} | "
            f"{tasks / wall if wall else 0:.1f} | "
            f"{metrics.get('task_progress', {}).get('completed_task_count', '')} | "
            f"{metrics.get('rows_read_count', 0)} | {metrics.get('read_bytes', 0) / 1e6:.1f} |"
        )
    out += ["", "| Hostname | Boot id | IP | CPUs | Memory | Kernel | Started (s) |"]
    out.append("| --- | --- | --- | ---: | --- | --- | ---: |")
    first = min(host["started"] for host in hosts)
    for host in sorted(hosts, key=lambda host: host["started"]):
        out.append(
            f"| `{host['hostname']}` | `{host['boot_id'][:8]}` | {host['ip']} | {host['cpus']} | "
            f"{host['mem_total']} | {host['kernel']} | {host['started'] - first:.1f} |"
        )
    sys.stdout.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
