# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the rents and risks queries on small examples with known results.

Run with `uv run scripts/pipeline/tests/test_rents_risks.py`. DuckDB runs the
same SQL as the Databricks job.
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
    ("75101", "arrondissement", "75101", "75056", "75", "11"),
    ("75056", "commune", "75056", "75056", "75", "11"),
    # A former code, now part of 49126.
    ("49069", "commune", "49126", "49126", "49", "52"),
    ("49126", "commune", "49126", "49126", "49", "52"),
]
Tables = dict[str, tuple[str, list[tuple[str | None, ...]]]]


def run(theme: str, tables: Tables) -> tuple[duckdb.DuckDBPyConnection, dict[str, int]]:
    """The theme run on `tables` (view -> header, rows); silver rows per reason."""
    database = duckdb.connect()
    for view, (header, rows) in tables.items():
        # Through a file, as the job reads it: `;` separated, every column as text.
        with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as file:
            csv.writer(file, delimiter=";").writerows([header.split(), *rows])
            file.flush()
            database.read_csv(file.name, all_varchar=True, sep=";", header=True).create(view)
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text)"
    )
    database.executemany("insert into codes values (?, ?, ?, ?, ?, ?)", CODES)
    database.sql(THEMES[theme]["silver"]).create("silver")
    database.sql(THEMES[theme]["gold"]).create("gold")
    return database, {r: n for _, r, n in database.execute(EXCLUSIONS_SQL).fetchall()}


def check_rents() -> None:
    header = "INSEE_C loypredm2 lwr_IPm2 upr_IPm2 TYPPRED nbobs_com"
    none: list[tuple[str | None, ...]] = []
    database, reasons = run(
        "rents",
        {
            "flats": (
                header,
                [
                    # Decimal commas, as in the file.
                    ("01001", "12,38", "9,61", "15,95", "maille", "10"),
                    ("75101", "35,38", "21,9", "57,17", "commune", "3451"),
                    # A former code and an unknown one: a rent cannot be merged.
                    ("49069", "10,0", "8,0", "12,0", "maille", "0"),
                    ("99999", "10,0", "8,0", "12,0", "maille", "0"),
                ],
            ),
            "small_flats": (header, none),
            "large_flats": (header, none),
            "houses": (header, [("01001", "11,44", "8,79", "14,9", "EPCI", "29")]),
        },
    )
    gold = {row[:4]: row[4:] for row in database.table("gold").fetchall()}
    assert gold == {
        ("commune", "01001", 2025, "flat"): (12.38, 9.61, 15.95, "maille", 10),
        ("arrondissement", "75101", 2025, "flat"): (35.38, 21.9, 57.17, "commune", 3451),
        ("commune", "01001", 2025, "house"): (11.44, 8.79, 14.9, "EPCI", 29),
    }, gold
    assert reasons == {"kept": 3, "former_code": 1, "out_of_cog": 1}, reasons


def check_risks() -> None:
    database, reasons = run(
        "risks",
        {
            "catnat": (
                "code_commune id_gaspar num_risque_jo date_debut",
                [
                    # One order, two hazards: two recognitions. The repeated row counts once.
                    ("01001", "A1", "ICB", "1999-12-25 12:00:00"),
                    ("01001", "A1", "ICB", "1999-12-25 12:00:00"),
                    ("01001", "A1", "MVT", "1999-12-25 12:00:00"),
                    ("01001", "A2", "SEC", "2018-07-01 00:00:00"),
                    ("01001", "A3", "TMP", "1987-10-15 00:00:00"),
                    # The same order on a former code and on its commune: once in 49126.
                    ("49069", "A4", "ICB", "2003-01-01 00:00:00"),
                    ("49126", "A4", "ICB", "2003-01-01 00:00:00"),
                    ("97501", "A5", "ICB", "2003-01-01 00:00:00"),
                ],
            ),
            "pprn": (
                "CODE_INSEE_COMMUNE CODE_PROCEDURE CODE_RISQUE_2 LIBELLE_ETAT APPROBATION",
                [
                    ("01001", "P1", "11", "Opposable", "2007-04-19"),
                    ("01001", "P2", "12", "Opposable", "1991-03-19"),
                    # Not opposable: prescribed only, or lapsed.
                    ("01001", "P3", "11", "Prescrit", None),
                    ("01001", "P4", "11", "Caduque", "2003-07-15"),
                    (None, "P5", None, None, None),
                ],
            ),
            "azi": (
                "cod_commune id_gaspar dat_diffusion",
                [("75056", "Z1", "1988-03-01 01:00:00")],
            ),
            "ddrm_risq": (
                "cod_commune num_risque",
                # 112 is a sub-risk of flood: only the two-digit family is a flag.
                [("01001", "11"), ("01001", "112"), ("01001", "13"), ("75056", "22")],
            ),
        },
    )
    gold = {row[1]: row[3:] for row in database.table("gold").fetchall()}
    no, yes = False, True
    assert gold == {
        "01001": (4, 1, 1, 1, 2018, 2, 1, no, yes, no, yes, no, no, no, no),
        "49126": (1, 1, 0, 0, 2003, 0, 0, no, no, no, no, no, no, no, no),
        "75056": (0, 0, 0, 0, None, 0, 0, yes, no, no, no, no, no, yes, no),
        # In the COG, in no register: true zeros.
        "01002": (0, 0, 0, 0, None, 0, 0, no, no, no, no, no, no, no, no),
    }, gold
    assert reasons == {"kept": 16, "out_of_cog": 1, "missing_commune": 1}, reasons


def main() -> None:
    check_rents()
    check_risks()
    sys.stdout.write("rents and risks ok\n")


if __name__ == "__main__":
    main()
