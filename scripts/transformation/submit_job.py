# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "databricks-sdk==0.171.0", "pymongo[srv]==4.15.3"]
# ///
"""Run the job of a theme on Databricks serverless and record its exclusions.

Run with `uv run --env-file .env scripts/transformation/submit_job.py <theme>`, after
`load_geography.py`; the themes are listed in `registry.py`. Needs a Databricks
profile in `~/.databrickscfg` (`homepedia`, or the one named by
DATABRICKS_CONFIG_PROFILE) and `MONGODB_URI`. The job reads R2 with the secrets
of the Databricks scope `homepedia`.

The job writes `silver/<source>/<version>/silver.parquet` and
`gold/<theme>/<run>/gold.parquet` to R2. This script copies the count of
excluded rows per year and reason to MongoDB `homepedia.rejects`, then prints
the gold key to give to `publish_gold.py`.
"""

import contextlib
import io
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import AlreadyExists, BadRequest, ResourceAlreadyExists
from databricks.sdk.service import catalog, compute, jobs, workspace
from pymongo import MongoClient, ReplaceOne
from registry import THEMES
from spark_job import REPORT
from storage import BUCKET, lineage_key, plan, r2

JOB = Path(__file__).with_name("spark_job.py")
CATALOG, SCHEMA, VOLUME = "workspace", "homepedia", "pipeline"


def submit(client: WorkspaceClient, theme: str, steps: dict) -> dict:
    """Upload the job and its plan, run it on serverless compute and return its report."""
    for create in (
        lambda: client.schemas.create(name=SCHEMA, catalog_name=CATALOG),
        lambda: client.volumes.create(
            catalog_name=CATALOG,
            schema_name=SCHEMA,
            name=VOLUME,
            volume_type=catalog.VolumeType.MANAGED,
        ),
    ):
        # BadRequest: the Free Edition answers it for a schema that already exists.
        with contextlib.suppress(AlreadyExists, BadRequest, ResourceAlreadyExists):
            create()
    remote = f"/Workspace/Users/{client.current_user.me().user_name}/homepedia/{JOB.name}"
    client.workspace.mkdirs(str(Path(remote).parent))
    client.workspace.upload(
        remote, JOB.read_bytes(), format=workspace.ImportFormat.RAW, overwrite=True
    )
    plan_path = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}/{theme}/plan.json"
    client.files.upload(plan_path, io.BytesIO(json.dumps(steps).encode()), overwrite=True)
    task = jobs.SubmitTask(
        task_key=theme,
        environment_key="default",
        spark_python_task=jobs.SparkPythonTask(python_file=remote, parameters=[plan_path]),
    )
    # openpyxl is installed only for the themes that read an Excel sheet.
    packages = ["openpyxl==3.1.5"] if any("sheet" in i for i in steps["inputs"]) else None
    environment = jobs.JobEnvironment(
        environment_key="default",
        spec=compute.Environment(environment_version="3", dependencies=packages),
    )
    run = client.jobs.submit(
        run_name=f"homepedia-{theme}", tasks=[task], environments=[environment]
    ).result(timeout=timedelta(minutes=60))
    logs = client.jobs.get_run_output(run.tasks[0].run_id).logs or ""
    line = next(line for line in logs.splitlines() if line.startswith(REPORT))
    return json.loads(line.removeprefix(REPORT))


def record_exclusions(run: str, source: str, version: str, exclusions: list[dict]) -> int:
    """One MongoDB document per year and reason: millions of rejected rows
    would not fit the free cluster, and each one stays in the silver file."""
    documents = [
        {"_id": f"{run}/{source}/{e['year']}/{e['reason']}", "run": run, "dataset": source, **e}
        | {"version": version}
        for e in exclusions
        if e["reason"] != "kept"
    ]
    if documents:
        with MongoClient(os.environ["MONGODB_URI"]) as mongo:
            mongo["homepedia"]["rejects"].bulk_write(
                [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in documents]
            )
    return len(documents)


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in THEMES:
        sys.exit(f"usage: submit_job.py <{'|'.join(THEMES)}>")
    theme = sys.argv[1]
    run = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    source = THEMES[theme]["source"]
    planned = plan(theme, run)
    # The bronze version the plan reads, not the latest one when the run is published.
    raw_key = planned["inputs"][0]["keys"][0]
    version = raw_key.split("/")[2]
    r2().put_object(
        Bucket=BUCKET,
        Key=lineage_key(planned["outputs"][1]["key"]),
        Body=json.dumps({"key": raw_key}),
        ContentType="application/json",
    )
    client = WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "homepedia"))
    report = submit(client, theme, planned)
    kept = sum(e["rows_count"] for e in report["exclusions"] if e["reason"] == "kept")
    # The keys first: a MongoDB failure must not hide the files the Job wrote.
    sys.stdout.write(
        f"silver {report['silver']['rows']:>9} rows  {report['silver']['key']}\n"
        f"       {kept:>9} kept\n"
        f"gold   {report['gold']['rows']:>9} rows  {report['gold']['key']}\n"
    )
    copied = record_exclusions(run, source, version, report["exclusions"])
    sys.stdout.write(f"{copied} exclusion counts copied to MongoDB homepedia.rejects\n")


if __name__ == "__main__":
    main()
