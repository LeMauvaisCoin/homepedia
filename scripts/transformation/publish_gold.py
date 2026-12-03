# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "psycopg[binary]==3.3.5", "pyarrow==22.0.0"]
# ///
"""Publish the gold indicators of a run to the database.

Run with `uv run --env-file .env scripts/transformation/publish_gold.py <theme> <gold key>`,
the key printed by `submit_job.py <theme>`, with `DATABASE_URL` set. The columns of
the gold file are those of the table `<theme>_indicators`. One transaction
loads the indicators under a new publication, withdraws the published one and
publishes the new one: readers see the old release or the new one, never a mix.
The withdrawn release is kept until the next publication.

A row whose territory is not in the database (a commune without a contour) is
left out and counted.
"""

import io
import json
import os
import sys

import psycopg
import pyarrow.parquet as pq
from psycopg import sql
from registry import THEMES
from storage import BUCKET, VINTAGE, collected, lineage_key, r2

DATASET = """
insert into public.datasets (source_code, version, bronze_prefix, collected_at)
values (%s, %s, %s, %s)
on conflict (source_code, version) do update set collected_at = excluded.collected_at
returning id
"""
LOAD = """
insert into {table} (publication_id, geography_version, {columns})
select %s, %s, {columns} from gold
where exists (
  select 1 from public.territories t
  where t.geography_version = %s and t.level = gold.level and t.code = gold.code
)
"""


def main() -> None:
    theme, gold_key = sys.argv[1:]
    if theme not in THEMES or not gold_key.startswith(f"gold/{theme}/"):
        sys.exit(f"usage: publish_gold.py <theme> gold/<theme>/<run>/gold.parquet, got {gold_key}")
    source = THEMES[theme]["source"]
    s3 = r2()
    try:
        lineage = s3.get_object(Bucket=BUCKET, Key=lineage_key(gold_key))
        raw_key = json.loads(lineage["Body"].read())["key"]
        version = raw_key.split("/")[2]
    except s3.exceptions.NoSuchKey:
        # A gold built before submit_job.py recorded its bronze key.
        raw_key, version = collected(theme)
        sys.stderr.write(f"no lineage for {gold_key}: recorded with bronze version {version}\n")
    collected_at = s3.head_object(Bucket=BUCKET, Key=raw_key)["LastModified"]
    gold = pq.read_table(io.BytesIO(s3.get_object(Bucket=BUCKET, Key=gold_key)["Body"].read()))
    table = sql.Identifier("public", f"{theme}_indicators")
    columns = sql.SQL(", ").join(map(sql.Identifier, gold.column_names))

    with psycopg.connect(os.environ["DATABASE_URL"]) as database, database.cursor() as cursor:
        cursor.execute(DATASET, (source, version, raw_key.rsplit("/", 1)[0] + "/", collected_at))
        (dataset,) = cursor.fetchone()
        # Deleting a publication deletes its indicators: only one withdrawn release is kept.
        cursor.execute(
            "delete from public.publications where scope = %s and status = 'withdrawn'", (theme,)
        )
        cursor.execute(
            "update public.publications set status = 'withdrawn'"
            " where scope = %s and status = 'published'",
            (theme,),
        )
        cursor.execute(
            "insert into public.publications (scope, geography_version, status, published_at)"
            " values (%s, %s, 'published', now()) returning id",
            (theme, VINTAGE),
        )
        (publication,) = cursor.fetchone()
        cursor.execute(
            "insert into public.publication_datasets (publication_id, dataset_id) values (%s, %s)",
            (publication, dataset),
        )
        # Through a temporary table: the gold keeps its own types until the insert casts them.
        cursor.execute(
            sql.SQL(
                "create temporary table gold on commit drop as"
                " select {columns} from {table} with no data"
            ).format(columns=columns, table=table)
        )
        with cursor.copy(sql.SQL("copy gold from stdin")) as copy:
            for row in gold.to_pylist():
                copy.write_row(tuple(row.values()))
        cursor.execute(
            sql.SQL(LOAD).format(table=table, columns=columns), (publication, VINTAGE, VINTAGE)
        )
        loaded = cursor.rowcount
        if not loaded:
            # Leaving the block on an error rolls back: the published release stays.
            sys.exit("nothing published: no row matches a territory, run load_geography.py first")
    sys.stdout.write(
        f"publication {publication}: {loaded} {theme} indicators published,"
        f" {gold.num_rows - loaded} left out (territory not in the database)\n"
    )


if __name__ == "__main__":
    main()
