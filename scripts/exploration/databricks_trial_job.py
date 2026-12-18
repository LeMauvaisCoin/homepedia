"""LEM-13: DVF price per square metre on Databricks serverless (PySpark).

Runs on Databricks, not locally: `scripts/exploration/databricks_trial.py` uploads it to the
workspace and submits it as a one-time serverless job. Arguments:

    databricks_trial_job.py <input glob> <output dir> <probe partitions>

Reads DVF géolocalisée CSV files (every column as a string, so geographic
codes keep their leading zeros), keeps simple residential sales and writes the
median price per square metre by commune, year and property type as Parquet.
Then reads the Parquet back and probes which hosts run the Python tasks.
The same rules are implemented in DuckDB by `databricks_trial.py` for the comparison.
"""

from __future__ import annotations

import http.client
import importlib.metadata
import json
import os
import socket
import sys
import time
import urllib.parse
from collections.abc import Iterator
from pathlib import Path

import pandas as pd
from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as sf

# Price bounds in euros per square metre: outside them a sale is a data error
# or not a market sale (symbolic price, wrong surface).
MIN_PRICE_M2 = 100
MAX_PRICE_M2 = 50_000


def price_per_m2(raw: DataFrame) -> DataFrame:
    """Median price per m² of single-dwelling sales by commune, year and type."""
    sales = raw.where(sf.col("nature_mutation") == "Vente").where(
        sf.col("valeur_fonciere").cast("double") > 0
    )
    # One sale (mutation) spans several rows: one per lot, parcel and land
    # culture. A dwelling repeats once per culture line, so dwellings are
    # deduplicated on their identifying columns before counting.
    dwellings = (
        sales.where(sf.col("code_type_local").isin("1", "2"))
        .select(
            "id_mutation",
            "id_parcelle",
            "lot1_numero",
            "code_type_local",
            "type_local",
            sf.col("surface_reelle_bati").cast("double").alias("surface"),
        )
        .distinct()
    )
    mutations = sales.groupBy("id_mutation").agg(
        sf.first("date_mutation").alias("date_mutation"),
        sf.first(sf.col("valeur_fonciere").cast("double")).alias("price"),
        sf.countDistinct("code_commune").alias("communes"),
        sf.first("code_commune").alias("code_commune"),
        sf.sum(sf.when(sf.col("code_type_local") == "4", 1).otherwise(0)).alias("commercial_rows"),
    )
    per_mutation = dwellings.groupBy("id_mutation").agg(
        sf.count("*").alias("dwellings"),
        sf.first("type_local").alias("type_local"),
        sf.sum("surface").alias("surface"),
    )
    simple = (
        mutations.join(per_mutation, "id_mutation")
        .where(
            (sf.col("dwellings") == 1)
            & (sf.col("communes") == 1)
            & (sf.col("commercial_rows") == 0)
            & (sf.col("surface") > 0)
        )
        .withColumn("price_m2", sf.col("price") / sf.col("surface"))
        .where(sf.col("price_m2").between(MIN_PRICE_M2, MAX_PRICE_M2))
    )
    return simple.groupBy(
        "code_commune", sf.substring("date_mutation", 1, 4).alias("year"), "type_local"
    ).agg(
        sf.count("*").alias("sales"),
        sf.percentile("price_m2", 0.5).alias("median_price_m2"),
    )


def local_ip() -> str:
    """Source address of the default route. A UDP connect sends no packet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            return probe.getsockname()[0]
    except OSError as error:
        return f"unavailable: {error}"


def read_text(path: str) -> str:
    file = Path(path)
    return file.read_text().strip() if file.exists() else "unknown"


def probe_hosts(spark: SparkSession, partitions: int) -> list[dict[str, str | int | float]]:
    """Run one Python task per partition and report where each one ran."""

    def describe(batches: Iterator[pd.DataFrame]) -> Iterator[pd.DataFrame]:
        started = time.time()
        rows = sum(len(batch) for batch in batches)
        time.sleep(2)  # Hold the slot so that partitions cannot all reuse one worker.
        meminfo = read_text("/proc/meminfo").splitlines()
        # Variable names only: values may hold credentials.
        env_names = sorted(
            name for name in os.environ if any(part in name for part in ("EXECUTOR", "HOST", "POD"))
        )
        yield pd.DataFrame(
            {
                "hostname": [socket.gethostname()],
                "boot_id": [read_text("/proc/sys/kernel/random/boot_id")],
                "ip": [local_ip()],
                "pid": [os.getpid()],
                "cpus": [os.cpu_count() or 0],
                "mem_total": [meminfo[0] if meminfo else "unknown"],
                "kernel": [" ".join(os.uname()[2:4])],
                "env_names": [",".join(env_names)],
                "rows": [rows],
                "started": [started],
            }
        )

    schema = (
        "hostname string, boot_id string, ip string, pid long, cpus long, mem_total string,"
        " kernel string, env_names string, rows long, started double"
    )
    probe = spark.range(0, partitions * 1000, numPartitions=partitions).mapInPandas(
        describe, schema
    )
    return [row.asDict() for row in probe.collect()]


# Outbound HTTPS targets: open data sources, package index and object stores.
# Without an R2 account only the network path can be checked: a made-up account
# subdomain fails the TLS handshake, and the bare R2 host serves a certificate
# that expired on 2026-09-09. Both behave the same from Databricks and a laptop.
TARGETS = {
    "data.gouv.fr": "https://files.data.gouv.fr/geo-dvf/latest/csv/2025/departements/2A.csv.gz",
    "pypi": "https://pypi.org/simple/boto3/",
    "r2": "https://r2.cloudflarestorage.com/",
    "aws_s3": "https://s3.us-east-2.amazonaws.com/",
    "example.com": "https://example.com/",
}


def connectivity() -> dict[str, str]:
    """HEAD each target from the driver and report the status or the error."""
    results = {}
    for name, url in TARGETS.items():
        parts = urllib.parse.urlsplit(url)
        connection = http.client.HTTPSConnection(parts.netloc, timeout=10)
        try:
            connection.request("HEAD", parts.path or "/")
            results[name] = f"HTTP {connection.getresponse().status}"
        except OSError as error:
            results[name] = f"{type(error).__name__}: {str(error)[:160]}"
        finally:
            connection.close()
    try:
        results["boto3"] = importlib.metadata.version("boto3")
    except importlib.metadata.PackageNotFoundError:
        results["boto3"] = "not installed"
        return results
    results["s3_protocol"] = s3_list(S3_ENDPOINT, S3_PUBLIC_BUCKET)
    return results


# Public AWS bucket read anonymously through an explicit endpoint, the same
# client code path as R2 (endpoint_url), so that only the credentials differ.
S3_ENDPOINT = "https://s3.us-east-1.amazonaws.com"
S3_PUBLIC_BUCKET = "noaa-ghcn-pds"


def s3_list(endpoint: str, bucket: str) -> str:
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config

    client = boto3.client(
        "s3", endpoint_url=endpoint, config=Config(signature_version=UNSIGNED), region_name="auto"
    )
    try:
        listing = client.list_objects_v2(Bucket=bucket, MaxKeys=3)
    except Exception as error:  # Any failure is a finding to report, not a crash.
        return f"{type(error).__name__}: {str(error)[:160]}"
    return f"listed {listing.get('KeyCount', 0)} objects"


def main() -> None:
    input_glob, output_dir, partitions = sys.argv[1], sys.argv[2], int(sys.argv[3])
    spark = SparkSession.builder.getOrCreate()
    timings: dict[str, float] = {}

    started = time.time()
    raw = spark.read.csv(input_glob, header=True, inferSchema=False)
    raw_rows = raw.count()
    timings["read_count_s"] = time.time() - started

    started = time.time()
    price_per_m2(raw).write.mode("overwrite").parquet(output_dir)
    timings["transform_write_s"] = time.time() - started

    started = time.time()
    written = spark.read.parquet(output_dir)
    written_rows = written.count()
    timings["read_back_s"] = time.time() - started

    started = time.time()
    hosts = probe_hosts(spark, partitions)
    timings["probe_s"] = time.time() - started

    started = time.time()
    network = connectivity()
    timings["connectivity_s"] = time.time() - started

    confs = {}
    for key in (
        "spark.databricks.clusterUsageTags.clusterId",
        "spark.databricks.clusterUsageTags.sparkVersion",
        "spark.sql.shuffle.partitions",
        "spark.databricks.workerNodeTypeId",
        "spark.executor.instances",
        "spark.databricks.compute",
    ):
        try:
            confs[key] = spark.conf.get(key)
        except Exception as error:  # Serverless refuses to read some keys.
            confs[key] = f"unavailable: {type(error).__name__}"

    report = {
        "input": input_glob,
        "output": output_dir,
        "raw_rows": raw_rows,
        "input_partitions": "unavailable on Spark Connect",
        "written_rows": written_rows,
        "timings": timings,
        "conf": confs,
        "probe_partitions": partitions,
        "distinct_hostnames": len({host["hostname"] for host in hosts}),
        "distinct_boot_ids": len({host["boot_id"] for host in hosts}),
        "distinct_pids": len({(host["hostname"], host["pid"]) for host in hosts}),
        "distinct_ips": len({host["ip"] for host in hosts}),
        "network": network,
        "hosts": hosts,
    }
    # The job output (stdout) is the only report readable without the Spark UI.
    sys.stdout.write("LEM13_REPORT " + json.dumps(report) + "\n")


if __name__ == "__main__":
    main()
