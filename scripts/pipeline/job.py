"""The Databricks job every theme runs: bronze files in, silver and gold Parquet out.

Runs on Databricks serverless (submitted by `run.py <theme>`), not locally.
Its only argument is the path of a JSON plan on the volume:

    {"inputs":  [{"view": "rows", "key": "raw/...", "member": "x.csv", "sep": ";"}],
     "outputs": [{"view": "silver", "sql": "...", "key": "silver/.../silver.parquet"}],
     "exclusions": "select ..."}

1. copy each input from R2 to the volume (`member` names a file to take out of
   a zip) and expose it as a view, every CSV column as text;
2. run each output query in order, write it as one Parquet file to R2 and
   expose it as a view for the next query;
3. print a report: rows per output and the result of the `exclusions` query.

The queries are plain SQL that Spark and DuckDB both run: the self-checks in
`tests/` run them on small examples without a cluster.
"""

import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ENDPOINT = "https://8613fa38c801e87e757f60d380673316.r2.cloudflarestorage.com"
BUCKET = "homepedia-data"
SECRETS = "homepedia"
REPORT = "PIPELINE_REPORT "


def fetch(s3, source: dict, directory: Path) -> Path:  # noqa: ANN001
    """Copy an input from R2 to `directory`; return the file to read."""
    target = directory / (source.get("member") or Path(source["key"]).name)
    directory.mkdir(parents=True, exist_ok=True)
    # Through local disk: a volume refuses the out-of-order writes of a parallel download.
    with tempfile.NamedTemporaryFile() as local:
        s3.download_fileobj(BUCKET, source["key"], local)
        local.flush()
        if "member" in source:
            with (
                zipfile.ZipFile(local.name) as archive,
                archive.open(source["member"]) as member,
                target.open("wb") as output,
            ):
                shutil.copyfileobj(member, output)
        else:
            shutil.copyfile(local.name, target)
    return target


def main() -> None:
    import boto3
    from pyspark.dbutils import DBUtils
    from pyspark.sql import SparkSession

    plan_path = Path(sys.argv[1])
    plan = json.loads(plan_path.read_text())
    spark = SparkSession.builder.getOrCreate()
    secrets = DBUtils(spark).secrets
    s3 = boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        region_name="auto",
        aws_access_key_id=secrets.get(SECRETS, "r2-access-key-id"),
        aws_secret_access_key=secrets.get(SECRETS, "r2-secret-access-key"),
    )
    work = plan_path.parent
    for source in plan["inputs"]:
        path = str(fetch(s3, source, work / "raw"))
        if path.endswith(".parquet"):
            frame = spark.read.parquet(path)
        else:
            # escape: the files double their quotes (RFC 4180), Spark expects a backslash.
            frame = spark.read.csv(
                path, header=True, inferSchema=False, escape='"', sep=source.get("sep", ",")
            )
        frame.createOrReplaceTempView(source["view"])

    report: dict[str, object] = {}
    for output in plan["outputs"]:
        directory = work / output["view"]
        # One file per output: the gold is small, the silver is read as a whole.
        spark.sql(output["sql"]).coalesce(1).write.mode("overwrite").parquet(str(directory))
        written = spark.read.parquet(str(directory))
        written.createOrReplaceTempView(output["view"])
        (part,) = directory.glob("part-*.parquet")
        s3.upload_file(str(part), BUCKET, output["key"])
        report[output["view"]] = {"key": output["key"], "rows": written.count()}
    report["exclusions"] = [row.asDict() for row in spark.sql(plan["exclusions"]).collect()]
    sys.stdout.write(REPORT + json.dumps(report) + "\n")


if __name__ == "__main__":
    main()
