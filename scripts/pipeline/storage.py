"""What the local pipeline scripts share: the R2 client and the keys they agree on."""

import json
import os
from pathlib import Path

import boto3
from botocore.client import BaseClient
from sales_job import BUCKET, ENDPOINT

__all__ = ["BUCKET", "CODES_KEY", "VINTAGE", "bronze", "r2"]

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


def bronze(source: str) -> tuple[str, str]:
    """Bronze key and version of a single-file source pinned in the collector."""
    (entry,) = [s for s in json.loads(SOURCES.read_text()) if s["source"] == source]
    return f"raw/{entry['dataset']}/{entry['version']}/{entry['filename']}", entry["version"]
