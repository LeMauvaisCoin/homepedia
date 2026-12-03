# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "duckdb==1.4.2", "openpyxl==3.1.5"]
# ///
"""Replay the job of a theme with DuckDB and compare its gold with the Databricks one.

Run with `uv run --env-file .env scripts/transformation/validate_job.py <theme> <gold key>`,
the key printed by `submit_job.py <theme>`, after any change to a query: the two
engines differ on details the self-checks cannot see. The inputs are kept in
`.cache/pipeline/`. Prints the rows found on one side only; none is the
expected result. Numbers are compared to six decimals.
"""

import sys
from pathlib import Path

import duckdb
from spark_job import BUCKET, column, fetch, filename
from storage import CODES_KEY, plan, r2

CACHE = Path(__file__).parents[2] / ".cache" / "pipeline"


def main() -> None:
    theme, gold_key = sys.argv[1:]
    s3 = r2()
    steps = plan(theme, "local")
    database = duckdb.connect()
    for source in steps["inputs"]:
        paths = []
        for key in source["keys"]:
            directory = CACHE / Path(key).parent
            path = directory / filename(key, source)
            # The codes are rewritten in place by load_geography.py: never trust a cached copy.
            if key == CODES_KEY or not path.exists():
                fetch(s3, key, source, directory)
            paths.append(str(path))
        reader = (
            database.read_parquet(paths)
            if paths[0].endswith(".parquet")
            else database.read_csv(
                paths, all_varchar=True, sep=source.get("sep", ","), quotechar='"', escapechar='"'
            )
        )
        renamed = ", ".join(f'"{name}" as {column(name)}' for name in reader.columns)
        reader.project(renamed).create_view(source["view"])
    for output in steps["outputs"]:
        database.sql(output["sql"]).create(output["view"])
    remote = CACHE / gold_key
    remote.parent.mkdir(parents=True, exist_ok=True)
    s3.download_file(BUCKET, gold_key, str(remote))
    database.read_parquet(str(remote)).create_view("databricks")

    columns = ", ".join(
        f"round({name}, 6) as {name}" if kind == "DOUBLE" else name
        for name, kind, *_ in database.sql("describe gold").fetchall()
    )
    tables = {"duckdb": database.table("gold"), "databricks": database.view("databricks")}
    sides = {name: table.project(columns) for name, table in tables.items()}
    differences = 0
    for side, other in (("duckdb", "databricks"), ("databricks", "duckdb")):
        only = sides[side].except_(sides[other]).fetchall()
        differences += len(only)
        for row in only[:10]:
            sys.stdout.write(f"only in {side}: {row}\n")
    (rows,) = database.sql("select count(*) from gold").fetchone()
    sys.stdout.write(f"{theme}: {rows} gold rows, {differences} differences with Databricks\n")
    sys.exit(1 if differences else 0)


if __name__ == "__main__":
    main()
