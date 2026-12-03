# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the rents queries of `sources/rent_map.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_rent_map.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import PARIS_CODES, connect, exclusions


def check_rents() -> None:
    header = "INSEE_C loypredm2 lwr_IPm2 upr_IPm2 TYPPRED nbobs_com"
    none: list[tuple[str | None, ...]] = []
    database = connect(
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
        PARIS_CODES,
    )
    reasons = exclusions(database)
    gold = {row[:4]: row[4:] for row in database.table("gold").fetchall()}
    assert gold == {
        ("commune", "01001", 2025, "flat"): (12.38, 9.61, 15.95, "maille", 10),
        ("arrondissement", "75101", 2025, "flat"): (35.38, 21.9, 57.17, "commune", 3451),
        ("commune", "01001", 2025, "house"): (11.44, 8.79, 14.9, "EPCI", 29),
    }, gold
    assert reasons == {"kept": 3, "former_code": 1, "out_of_cog": 1}, reasons


def main() -> None:
    check_rents()
    sys.stdout.write("rent_map ok\n")


if __name__ == "__main__":
    main()
