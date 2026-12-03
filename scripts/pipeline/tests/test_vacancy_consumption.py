# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the vacancy and consumption queries on small examples with known results.

Run with `uv run scripts/pipeline/tests/test_vacancy_consumption.py`. DuckDB
runs the same SQL as the Databricks job.
"""

import csv
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from themes import EXCLUSIONS_SQL, THEMES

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
Rows = list[tuple[str | None, ...]]


def run(theme: str, header: list[str], rows: Rows) -> tuple[dict, dict[str, int]]:
    """Gold rows by (level, code, year), and the silver rows per exclusion reason."""
    database = duckdb.connect()
    # Through a file, as the job reads it: every column as text.
    with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as file:
        csv.writer(file).writerows([header, *rows])
        file.flush()
        database.read_csv(file.name, all_varchar=True, header=True).create("rows")
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text)"
    )
    database.executemany("insert into codes values (?, ?, ?, ?, ?, ?)", CODES)
    database.sql(THEMES[theme]["silver"]).create("silver")
    database.sql(THEMES[theme]["gold"]).create("gold")
    reasons: dict[str, int] = {}
    for _, reason, count in database.execute(EXCLUSIONS_SQL).fetchall():
        reasons[reason] = reasons.get(reason, 0) + count
    return {row[:3]: row[3:] for row in database.table("gold").fetchall()}, reasons


def check_vacancy() -> None:
    vintages = range(20, 27)
    header = ["CODGEO_26"]
    for vintage in vintages:
        stock = [f"ff_pp_total_{vintage}"] if vintage < 26 else []
        header += [*stock, f"pp_vacant_{vintage}", f"pp_vacant_plus_2ans_{vintage}"]

    def commune(code: str, by_vintage: dict[int, tuple[str, str, str]]) -> tuple[str, ...]:
        """A row of the file: (stock, vacant, vacant for two years) per vintage, else 0."""
        cells = [code]
        for vintage in vintages:
            stock, vacant, long_vacant = by_vintage.get(vintage, ("0", "0", "0"))
            cells += [*([stock] if vintage < 26 else []), vacant, long_vacant]
        return tuple(cells)

    gold, reasons = run(
        "vacancy",
        header,
        [
            # `s` is statistical secrecy; the 2026 vintage has no stock.
            commune("01001", {25: ("361", "s", "s"), 26: ("", "16", "s")}),
            # Lyon is given by arrondissement: the commune is their sum, unless one is secret.
            commune("69381", {25: ("100", "10", "4"), 26: ("", "12", "s")}),
            commune("69382", {25: ("200", "30", "6"), 26: ("", "8", "3")}),
            commune("97127", {25: ("13991", "0", "0")}),
        ],
    )
    recent = {key: value for key, value in gold.items() if key[2] >= 2025}
    assert recent == {
        ("commune", "01001", 2025): (361, None, None),
        ("commune", "01001", 2026): (None, 16, None),
        ("arrondissement", "69381", 2025): (100, 10, 4),
        ("arrondissement", "69381", 2026): (None, 12, None),
        ("arrondissement", "69382", 2025): (200, 30, 6),
        ("arrondissement", "69382", 2026): (None, 8, 3),
        ("commune", "69123", 2025): (300, 40, 10),
        ("commune", "69123", 2026): (None, 20, None),
    }, recent
    # A true zero stays a zero, and only the last five vintages are published.
    assert gold["commune", "01001", 2024] == (0, 0, 0), gold
    assert min(year for _, _, year in gold) == 2022, gold
    assert reasons == {"kept": 21, "out_of_cog": 7}, reasons


def check_consumption() -> None:
    # Column names as the job cleans them: `Conso totale (MWh)` -> `Conso_totale__MWh_`.
    header = [
        *("OPERATEUR", "FILIERE", "annee", "Code_Commune", "CODE_CATEGORIE_CONSOMMATION"),
        *("CODE_GRAND_SECTEUR", "CODE_SECTEUR_NAF2", "Nb_sites", "Conso_totale__MWh_"),
        "nombre_de_mailles_secretisees",
    ]
    home = ("RES", "RESIDENTIEL", None)
    gold, reasons = run(
        "consumption",
        header,
        [
            # Two operators of one energy are summed; a hidden cell has no value.
            # Sites are yearly averages: 274.6 + 0.6 is 275, not 274 + 0.
            ("Enedis", "Electricité", "2025", "01001", *home, "274.6", "908.035", "0.0"),
            ("Régie", "Electricité", "2025", "01001", *home, "0.6", "0.2", "0.0"),
            ("Régie", "Electricité", "2025", "01001", *home, None, None, "1.0"),
            # Residential by its category, even when the sector is unknown.
            ("GRDF", "Gaz", "2025", "01001", "RES", "INCONNU", None, "10.0", "120.5", "0.0"),
            # Not residential, and a year before the published window.
            ("Enedis", "Electricité", "2025", "01001", "ENT", "TERTIAIRE", "55", "3.0", "9", "0.0"),
            ("Enedis", "Electricité", "2020", "01001", *home, "270.0", "900.0", "0.0"),
            # Served, everything hidden: no value, one withheld cell. No gas row: not served.
            ("Enedis", "Electricité", "2025", "01002", *home, None, None, "1.0"),
            # A former code is counted in the commune that now holds it.
            ("Enedis", "Electricité", "2025", "49069", *home, "5.0", "10.0", "0.0"),
            ("Enedis", "Electricité", "2025", "49126", *home, "7.0", "20.25", "0.0"),
            # An arrondissement (the file before 2018) and an unknown code: not published.
            ("Enedis", "Electricité", "2025", "69381", *home, "9.0", "9.0", "0.0"),
            ("Enedis", "Electricité", "2025", "99999", *home, "9.0", "9.0", "0.0"),
        ],
    )
    values = {
        key: tuple(None if value is None else float(value) for value in row)
        for key, row in gold.items()
    }
    assert values == {
        ("commune", "01001", 2025): (275, 908.235, 1, 10, 120.5, 0),
        ("commune", "01002", 2025): (None, None, 1, None, None, None),
        ("commune", "49126", 2025): (12, 30.25, 0, None, None, None),
    }, values
    assert reasons == {"kept": 10, "out_of_cog": 1}, reasons


def main() -> None:
    check_vacancy()
    check_consumption()
    sys.stdout.write("vacancy and consumption ok\n")


if __name__ == "__main__":
    main()
