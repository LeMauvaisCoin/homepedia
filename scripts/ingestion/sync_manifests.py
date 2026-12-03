# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3"]
# ///
"""LEM-55: copy every R2 run manifest to the MongoDB `manifests` collection.

Each collection run already does it for its own manifest; this script backfills
older manifests or repairs a run whose MongoDB copy failed. Run with
`uv run --env-file .env scripts/ingestion/sync_manifests.py`. Safe to run again.
"""

import json
import sys

from collect_files import BUCKET, client, index_manifest

PREFIX = "raw/_manifests/"


def main() -> None:
    s3 = client()
    keys = [
        item["Key"]
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX)
        for item in page.get("Contents", [])
    ]
    for key in keys:
        entries = json.loads(s3.get_object(Bucket=BUCKET, Key=key)["Body"].read())
        index_manifest(key.removeprefix(PREFIX).removesuffix(".json"), entries)
    sys.stdout.write(f"{len(keys)} manifests copied to MongoDB homepedia.manifests\n")


if __name__ == "__main__":
    main()
