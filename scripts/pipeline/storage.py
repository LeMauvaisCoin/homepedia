"""What the local pipeline scripts share: the R2 client and the keys they agree on."""

import json
import os
from pathlib import Path

import boto3
from botocore.client import BaseClient
from job import BUCKET, ENDPOINT
from themes import EXCLUSIONS_SQL, THEMES

__all__ = ["BUCKET", "CODES_KEY", "VINTAGE", "collected", "plan", "r2"]

VINTAGE = "cog-2025"
# Every commune code a source may carry, resolved to its territory (geography.py).
CODES_KEY = "silver/cog/2025/codes.parquet"
SOURCES = Path(__file__).parents[1] / "bronze" / "sources.json"


def r2() -> BaseClient:
    return boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        region_name="auto",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    )


def latest(dataset: str) -> tuple[list[str], str]:
    """Keys and version of the latest collected version of a dataset."""
    s3, prefix = r2(), f"raw/{dataset}/"
    listing = s3.list_objects_v2(Bucket=BUCKET, Prefix=prefix, Delimiter="/")
    version = max(p["Prefix"].removeprefix(prefix).strip("/") for p in listing["CommonPrefixes"])
    pages = s3.get_paginator("list_objects_v2").paginate(
        Bucket=BUCKET, Prefix=f"{prefix}{version}/"
    )
    return [item["Key"] for page in pages for item in page["Contents"]], version


def bronze(source: str, how: dict) -> tuple[list[str], str]:
    """Bronze keys and version an input is read from.

    `dataset` reads every file of the latest version of a dataset the paged
    collector wrote, `key` one file collected once and left out of
    `sources.json`. Otherwise the file is an entry of the collector, picked by
    `file` when the source has several; an entry the collector does not pin is
    read in its latest collected version.
    """
    if "dataset" in how:
        return latest(how["dataset"])
    if "key" in how:
        return [how["key"]], how["key"].split("/")[2]
    (entry,) = [
        s
        for s in json.loads(SOURCES.read_text())
        if s["source"] == source and how.get("file") in (None, s["filename"])
    ]
    version = entry.get("version") or latest(entry["dataset"])[1]
    # The collector compresses the entries it marks `gzip`.
    name = entry["filename"] + (".gz" if entry.get("gzip") else "")
    return [f"raw/{entry['dataset']}/{version}/{name}"], version


def collected(name: str) -> tuple[str, str]:
    """First bronze key and version a theme is read from: those of its first input."""
    theme = THEMES[name]
    keys, version = bronze(theme["source"], next(iter(theme["inputs"].values())))
    return keys[0], version


def plan(name: str, run: str) -> dict:
    """What `job.py` does for a theme: inputs, queries and the keys it writes."""
    theme = THEMES[name]
    _, version = collected(name)
    dated = f"{version[:4]}-{version[4:6]}-{version[6:]}"
    inputs = [
        {"view": view, "keys": bronze(theme["source"], how)[0]}
        # `{date}` in a member name is the version as the publisher writes it: 2026-11-02.
        | {
            k: v.format(date=dated) if isinstance(v, str) else v
            for k, v in how.items()
            if k not in ("file", "dataset", "key")
        }
        for view, how in theme["inputs"].items()
    ]
    return {
        "inputs": [*inputs, {"view": "codes", "keys": [CODES_KEY]}],
        "outputs": [
            {
                "view": "silver",
                "sql": theme["silver"],
                "key": f"silver/{theme['source']}/{version}/silver.parquet",
            },
            {"view": "gold", "sql": theme["gold"], "key": f"gold/{name}/{run}/gold.parquet"},
        ],
        "exclusions": EXCLUSIONS_SQL,
    }
