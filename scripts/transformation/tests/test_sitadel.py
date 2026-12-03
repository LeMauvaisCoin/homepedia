# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the construction queries of `sources/sitadel.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_sitadel.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_construction() -> None:
    header = (
        "COMM TYPE_DAU NUM_DAU ETAT_DAU DATE_REELLE_AUTORISATION"
        " NB_LGT_TOT_CREES NB_LGT_IND_CREES NB_LGT_COL_CREES"
    )
    gold, reasons = run(
        "construction",
        {
            "rows": (
                header,
                [
                    # Authorised, started and completed permissions count; a cancelled one does not.
                    ("01001", "PC", "P1", "2", "2025-03-01", "1", "1", "0"),
                    ("01001", "PC", "P2", "5", "2025-06-01", "15", "0", "15"),
                    ("01001", "PC", "P3", "6", "2025-09-01", "2", "2", "0"),
                    ("01001", "PC", "P4", "4", "2025-09-01", "40", "0", "40"),
                    # The same number under another permission type is another permission.
                    ("01001", "DP", "P1", "2", "2025-03-22", "1", "0", "1"),
                    # A former code joins its commune; years outside the window are left out.
                    ("49069", "PC", "P5", "2", "2025-01-10", "3", "3", "0"),
                    ("01001", "PC", "P6", "6", "2020-01-10", "9", "9", "0"),
                    ("01001", "PC", "P7", "2", "2026-01-10", "9", "9", "0"),
                    ("99999", "PC", "P8", "2", "2025-01-10", "9", "9", "0"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (4, 19, 3, 16, 17),
        # In the COG, without a permission that year: true zeros.
        ("commune", "01002", 2025): (0, 0, 0, 0, 0),
        ("commune", "69123", 2025): (0, 0, 0, 0, 0),
        ("commune", "49126", 2025): (1, 3, 3, 0, 0),
        ("departement", "01", 2025): (4, 19, 3, 16, 17),
        ("departement", "49", 2025): (1, 3, 3, 0, 0),
        ("region", "84", 2025): (4, 19, 3, 16, 17),
        ("region", "52", 2025): (1, 3, 3, 0, 0),
        ("national", "FR", 2025): (5, 22, 6, 16, 17),
    }, gold
    assert reasons == {"kept": 7, "cancelled": 1, "out_of_cog": 1}, reasons


def main() -> None:
    check_construction()
    sys.stdout.write("sitadel ok\n")


if __name__ == "__main__":
    main()
