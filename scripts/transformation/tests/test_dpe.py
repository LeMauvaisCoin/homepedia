# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the energy queries on a small example with known results.

Run with `uv run scripts/transformation/tests/test_dpe.py`. DuckDB runs the same
SQL as the Databricks job: one diagnosis per counting rule, then the indicators.
"""

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from registry import EXCLUSIONS_SQL
from sources.dpe import GOLD_SQL, SILVER_SQL

# (number, replaces, building, label, consumption, commune)
ROWS = [
    # Kept: five houses in 01001, enough for a median.
    ("kept-1", None, "maison", "A", "50", "01001"),
    ("kept-2", None, "maison", "C", "150", "01001"),
    ("kept-3", None, "maison", "D", "200", "01001"),
    ("kept-4", None, "maison", "F", "350", "01001"),
    # A consumption that is not a number: counted, ignored by the median.
    ("kept-5", None, "maison", "G", None, "01001"),
    # Kept: a flat in an arrondissement, a former code as the BAN writes it.
    ("kept-6", None, "appartement", "E", "260", "69381"),
    ("kept-7", None, "maison", "B", "90", "old 49069"),
    # The new diagnosis of a dwelling replaces the old one.
    ("kept-8", "replaced", "appartement", "C", "120", "01001"),
    ("replaced", None, "appartement", "G", "500", "01001"),
    # Excluded, one diagnosis per reason.
    ("whole_building", None, "immeuble", "D", "200", "01001"),
    ("missing_commune", None, "maison", "D", "200", None),
    ("out_of_cog", None, "maison", "D", "200", "97701"),
]
CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    ("49069", "commune", "49126", "49126", "49", "52"),
]
EXCLUDED = {row[0] for row in ROWS if not row[0].startswith("kept-")}


def main() -> None:
    database = duckdb.connect()
    database.execute(
        "create table rows (numero_dpe text, numero_dpe_remplace text, type_batiment text,"
        " etiquette_dpe text, conso_5_usages_par_m2_ep text, code_insee_ban text,"
        " date_etablissement_dpe text)"
    )
    database.executemany("insert into rows values (?, ?, ?, ?, ?, ?, '2025-03-01')", ROWS)
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text)"
    )
    database.executemany("insert into codes values (?, ?, ?, ?, ?, ?)", CODES)
    database.sql(SILVER_SQL).create("silver")
    database.sql(GOLD_SQL).create("gold")

    reasons = database.execute("select numero_dpe, exclusion from silver").fetchall()
    assert {n: r for n, r in reasons if r} == {reason: reason for reason in EXCLUDED}, reasons
    counted = {reason: count for _, reason, count in database.execute(EXCLUSIONS_SQL).fetchall()}
    assert counted == {"kept": 8} | dict.fromkeys(EXCLUDED, 1), counted

    gold = {row[:2] + row[3:4]: row[4:] for row in database.table("gold").fetchall()}
    # Five houses: labels counted, median of the four known consumptions (50, 150, 200, 350).
    assert gold["commune", "01001", "Maison"] == (5, 1, 0, 1, 1, 0, 1, 1, 175), gold
    # Under five diagnoses: counts published, median not.
    assert gold["commune", "01001", "Appartement"] == (1, 0, 0, 1, 0, 0, 0, 0, None), gold
    # The arrondissement counts once at its own level and once in its commune.
    assert gold["arrondissement", "69381", "Appartement"][0] == 1, gold
    assert gold["commune", "69123", "Appartement"][0] == 1, gold
    # `old 49069` is counted in the commune that now holds the code.
    assert gold["commune", "49126", "Maison"][0] == 1, gold
    assert gold["national", "FR", "Maison"][0] == 6, gold
    sys.stdout.write("energy ok\n")


if __name__ == "__main__":
    main()
