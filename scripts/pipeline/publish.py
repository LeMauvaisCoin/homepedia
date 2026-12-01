# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "psycopg[binary]==3.3.5", "pyarrow==22.0.0"]
# ///
"""LEM-19: publish the gold sales indicators of a run to the database.

Run with `uv run --env-file .env scripts/pipeline/publish.py <gold key>`, the
key printed by `run.py sales`, with `DATABASE_URL` set. One transaction loads
the indicators under a new publication, withdraws the published one and
publishes the new one: readers see the old release or the new one, never a mix.
The withdrawn release is kept until the next publication.
"""

import io
import os
import sys

import psycopg
import pyarrow.parquet as pq
from storage import BUCKET, VINTAGE, bronze, r2

SCOPE = "sales"
COLUMNS = (
    "level",
    "code",
    "year",
    "dwelling_type",
    "sale_type",
    "sales_count",
    "median_price_m2",
    "q25_price_m2",
    "q75_price_m2",
    "median_price",
    "median_surface",
)
DATASET = """
insert into public.datasets (source_code, version, bronze_prefix, collected_at)
values ('dvf', %s, %s, %s)
on conflict (source_code, version) do update set collected_at = excluded.collected_at
returning id
"""
COPY = (
    "copy public.sales_indicators (publication_id, geography_version, "
    + ", ".join(COLUMNS)
    + ") from stdin"
)


def main() -> None:
    (gold_key,) = sys.argv[1:]
    s3 = r2()
    raw_key, version = bronze("dvf")
    collected_at = s3.head_object(Bucket=BUCKET, Key=raw_key)["LastModified"]
    body = s3.get_object(Bucket=BUCKET, Key=gold_key)["Body"].read()
    rows = pq.read_table(io.BytesIO(body), columns=list(COLUMNS)).to_pylist()

    with psycopg.connect(os.environ["DATABASE_URL"]) as database, database.cursor() as cursor:
        cursor.execute(DATASET, (version, raw_key.rsplit("/", 1)[0] + "/", collected_at))
        (dataset,) = cursor.fetchone()
        # Deleting a publication deletes its indicators: only one withdrawn release is kept.
        cursor.execute(
            "delete from public.publications where scope = %s and status = 'withdrawn'", (SCOPE,)
        )
        cursor.execute(
            "update public.publications set status = 'withdrawn'"
            " where scope = %s and status = 'published'",
            (SCOPE,),
        )
        cursor.execute(
            "insert into public.publications (scope, geography_version, status, published_at)"
            " values (%s, %s, 'published', now()) returning id",
            (SCOPE, VINTAGE),
        )
        (publication,) = cursor.fetchone()
        cursor.execute(
            "insert into public.publication_datasets (publication_id, dataset_id) values (%s, %s)",
            (publication, dataset),
        )
        with cursor.copy(COPY) as copy:
            for row in rows:
                copy.write_row((publication, VINTAGE, *(row[name] for name in COLUMNS)))
    sys.stdout.write(f"publication {publication}: {len(rows)} sales indicators published\n")


if __name__ == "__main__":
    main()
