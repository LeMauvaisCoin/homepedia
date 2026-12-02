"""The Databricks job every theme runs: bronze files in, silver and gold Parquet out.

Runs on Databricks serverless (submitted by `run.py <theme>`), not locally.
Its only argument is the path of a JSON plan on the volume:

    {"inputs":  [{"view": "rows", "keys": ["raw/..."], "member": "x.csv", "sep": ";",
                  "encoding": "cp1252", "multiline": true}],
     "outputs": [{"view": "silver", "sql": "...", "key": "silver/.../silver.parquet"}],
     "exclusions": "select ..."}

1. copy the files of each input from R2 to the volume (`member` names a file to
   take out of a zip, `encoding` a file to rewrite in UTF-8, `multiline` a
   file with line breaks inside quoted fields) and expose them together as a view, every
   CSV column as text and every column name reduced to letters, digits and `_`;
2. run each output query in order, write it as one Parquet file to R2 and
   expose it as a view for the next query;
3. print a report: rows per output and the result of the `exclusions` query.

The queries are plain SQL that Spark and DuckDB both run: the self-checks in
`tests/` run them on small examples without a cluster.
"""

import json
import re
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ENDPOINT = "https://8613fa38c801e87e757f60d380673316.r2.cloudflarestorage.com"
BUCKET = "homepedia-data"
SECRETS = "homepedia"
REPORT = "PIPELINE_REPORT "


def fetch(s3, key: str, source: dict, directory: Path) -> Path:  # noqa: ANN001
    """Copy a file of an input from R2 to `directory`; return the file to read."""
    target = directory / (source.get("member") or Path(key).name)
    directory.mkdir(parents=True, exist_ok=True)
    # Through local disk: a volume refuses the out-of-order writes of a parallel download.
    with tempfile.TemporaryDirectory() as local:
        downloaded = Path(local) / "download"
        s3.download_file(BUCKET, key, str(downloaded))
        if "member" in source:
            with zipfile.ZipFile(downloaded) as archive:
                downloaded = Path(archive.extract(source["member"], local))
        if "encoding" in source:
            with (
                downloaded.open(encoding=source["encoding"], newline="") as text,
                target.open("w", encoding="utf-8", newline="") as output,
            ):
                shutil.copyfileobj(text, output)
        else:
            shutil.copyfile(downloaded, target)
    return target


def column(name: str) -> str:
    """A column name both engines read without quoting: `lwr.IPm2` -> `lwr_IPm2`."""
    return re.sub(r"\W", "_", name)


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
        paths = [str(fetch(s3, key, source, work / "raw")) for key in source["keys"]]
        if paths[0].endswith(".parquet"):
            frame = spark.read.parquet(*paths)
        else:
            # escape: the files double their quotes (RFC 4180), Spark expects a backslash.
            # multiLine reads a file on one core: only for the files that need it.
            frame = spark.read.csv(
                paths,
                header=True,
                inferSchema=False,
                escape='"',
                sep=source.get("sep", ","),
                multiLine=source.get("multiline", False),
            )
        frame.toDF(*map(column, frame.columns)).createOrReplaceTempView(source["view"])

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
