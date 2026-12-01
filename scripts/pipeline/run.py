# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "databricks-sdk==0.171.0", "pymongo[srv]==4.15.3"]
# ///
"""LEM-19: run a pipeline job on Databricks serverless and record its exclusions.

Run with `uv run --env-file .env scripts/pipeline/run.py sales`, after
`geography.py`. Needs a Databricks profile in `~/.databrickscfg` (`homepedia`,
or the one named by DATABRICKS_CONFIG_PROFILE) and `MONGODB_URI`. The job reads
R2 with the secrets of the Databricks scope `homepedia`.

The job writes `silver/dvf/<version>/silver.parquet` and
`gold/sales/<run>/gold.parquet` to R2. This script copies the count of excluded
mutations per year and reason to MongoDB `homepedia.rejects`, then prints the
gold key to give to `publish.py`.
"""

import contextlib
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import AlreadyExists, BadRequest, ResourceAlreadyExists
from databricks.sdk.service import catalog, compute, jobs, workspace
from pymongo import MongoClient, ReplaceOne
from sales_job import REPORT
from storage import CODES_KEY, bronze

JOB = Path(__file__).with_name("sales_job.py")
CATALOG, SCHEMA, VOLUME = "workspace", "homepedia", "pipeline"


def submit(client: WorkspaceClient, parameters: list[str]) -> dict:
    """Upload the job, run it on serverless compute and return its report."""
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
    task = jobs.SubmitTask(
        task_key="sales",
        environment_key="default",
        spark_python_task=jobs.SparkPythonTask(python_file=remote, parameters=parameters),
    )
    environment = jobs.JobEnvironment(
        environment_key="default", spec=compute.Environment(environment_version="3")
    )
    run = client.jobs.submit(
        run_name="homepedia-sales", tasks=[task], environments=[environment]
    ).result(timeout=timedelta(minutes=60))
    logs = client.jobs.get_run_output(run.tasks[0].run_id).logs or ""
    line = next(line for line in logs.splitlines() if line.startswith(REPORT))
    return json.loads(line.removeprefix(REPORT))


def record_exclusions(run: str, version: str, exclusions: list[dict]) -> int:
    """One MongoDB document per year and reason: millions of rejected mutations
    would not fit the free cluster, and each one stays in the silver file."""
    documents = [
        {"_id": f"{run}/dvf/{e['year']}/{e['reason']}", "run": run, "dataset": "dvf", **e}
        | {"version": version}
        for e in exclusions
        if e["reason"] != "kept"
    ]
    with MongoClient(os.environ["MONGODB_URI"]) as mongo:
        mongo["homepedia"]["rejects"].bulk_write(
            [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in documents]
        )
    return len(documents)


def main() -> None:
    if sys.argv[1:] != ["sales"]:
        sys.exit("usage: run.py sales")
    run = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    raw_key, version = bronze("dvf")
    client = WorkspaceClient(profile=os.environ.get("DATABRICKS_CONFIG_PROFILE", "homepedia"))
    volume = f"/Volumes/{CATALOG}/{SCHEMA}/{VOLUME}/sales"
    report = submit(
        client, [raw_key, CODES_KEY, f"silver/dvf/{version}/", f"gold/sales/{run}/", volume]
    )
    kept = sum(e["mutations"] for e in report["exclusions"] if e["reason"] == "kept")
    lines = [
        f"silver {report['silver']['rows']:>9} mutations  {report['silver']['key']}",
        f"       {kept:>9} kept",
        f"gold   {report['gold']['rows']:>9} rows       {report['gold']['key']}",
        f"{record_exclusions(run, version, report['exclusions'])} exclusion counts"
        " copied to MongoDB homepedia.rejects",
    ]
    sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
