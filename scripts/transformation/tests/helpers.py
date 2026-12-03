"""What the self-checks of `sources/` share: a theme run with DuckDB on small tables.

DuckDB runs the same SQL as the Databricks job. Not a test: imported by the
`test_*.py` files next to it.
"""

import csv
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from registry import EXCLUSIONS_SQL, THEMES

CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    ("69382", "arrondissement", "69382", "69123", "69", "84"),
    ("69123", "commune", "69123", "69123", "69", "84"),
    # A former code, now part of 49126.
    ("49069", "commune", "49126", "49126", "49", "52"),
    ("49126", "commune", "49126", "49126", "49", "52"),
]
# The same with Paris in place of Lyon, for the sources that give Paris by arrondissement.
PARIS_CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("75101", "arrondissement", "75101", "75056", "75", "11"),
    ("75056", "commune", "75056", "75056", "75", "11"),
    ("49069", "commune", "49126", "49126", "49", "52"),
    ("49126", "commune", "49126", "49126", "49", "52"),
]
Codes = list[tuple[str, ...]]
Rows = list[tuple[str | None, ...]]
# View of the job -> its header (space separated, or a list) and its rows.
Tables = dict[str, tuple[str | list[str], Rows]]


def connect(theme: str, tables: Tables, codes: Codes = CODES) -> duckdb.DuckDBPyConnection:
    """The theme run on `tables`: a database with its `silver` and `gold`."""
    database = duckdb.connect()
    for view, (header, rows) in tables.items():
        # Through a file, as the job reads it: every column as text.
        with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as file:
            names = header.split() if isinstance(header, str) else header
            csv.writer(file).writerows([names, *rows])
            file.flush()
            database.read_csv(file.name, all_varchar=True, header=True).create(view)
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text, restored_on text)"
    )
    # A seventh value is the date a commune was restored out of another.
    database.executemany(
        "insert into codes values (?, ?, ?, ?, ?, ?, ?)", [(*c, None)[:7] for c in codes]
    )
    database.sql(THEMES[theme]["silver"]).create("silver")
    database.sql(THEMES[theme]["gold"]).create("gold")
    return database


def exclusions(database: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """The silver rows per exclusion reason, every year together."""
    reasons: dict[str, int] = {}
    for _, reason, count in database.execute(EXCLUSIONS_SQL).fetchall():
        reasons[reason] = reasons.get(reason, 0) + count
    return reasons


def run(theme: str, tables: Tables, codes: Codes = CODES) -> tuple[dict, dict[str, int]]:
    """Gold rows by (level, code, year), and the silver rows per exclusion reason."""
    database = connect(theme, tables, codes)
    gold = {
        row[:3]: tuple(float(v) if hasattr(v, "as_tuple") else v for v in row[3:])
        for row in database.table("gold").fetchall()
    }
    return gold, exclusions(database)
