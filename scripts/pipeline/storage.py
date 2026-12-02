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


def bronze(source: str, filename: str | None = None) -> tuple[str, str]:
    """Bronze key and version of a file of the collector; `filename` picks one
    when the source has several. A source the collector does not pin is read
    in its latest collected version."""
    (entry,) = [
        s
        for s in json.loads(SOURCES.read_text())
        if s["source"] == source and filename in (None, s["filename"])
    ]
    version = entry.get("version")
    if version is None:
        prefix = f"raw/{entry['dataset']}/"
        listing = r2().list_objects_v2(Bucket=BUCKET, Prefix=prefix, Delimiter="/")
        version = max(
            p["Prefix"].removeprefix(prefix).strip("/") for p in listing["CommonPrefixes"]
        )
    return f"raw/{entry['dataset']}/{version}/{entry['filename']}", version


def collected(name: str) -> tuple[str, str]:
    """Bronze key and version a theme is read from: those of its first input."""
    theme = THEMES[name]
    return bronze(theme["source"], next(iter(theme["inputs"].values())).get("file"))


def plan(name: str, run: str) -> dict:
    """What `job.py` does for a theme: inputs, queries and the keys it writes."""
    theme = THEMES[name]
    _, version = collected(name)
    dated = f"{version[:4]}-{version[4:6]}-{version[6:]}"
    inputs = [
        {"view": view, "key": bronze(theme["source"], how.get("file"))[0]}
        # `{date}` in a member name is the version as the publisher writes it: 2026-11-02.
        | {key: value.format(date=dated) for key, value in how.items() if key != "file"}
        for view, how in theme["inputs"].items()
    ]
    return {
        "inputs": [*inputs, {"view": "codes", "key": CODES_KEY}],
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
