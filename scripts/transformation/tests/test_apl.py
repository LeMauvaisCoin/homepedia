# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the medical access queries of `sources/apl.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_apl.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import Rows, run


def check_medical_access() -> None:
    header = "code apl apl_under_65 standardized_population population"
    none: Rows = []
    gold, reasons = run(
        "medical_access",
        {
            "apl_2022": (header, none),
            # Restored after the year of the sheet: an APL for no inhabitant, left out.
            "apl_2023": (header, [("01002", "3.2", "2.9", "0", "0")]),
            "apl_2024": (
                header,
                [
                    ("01001", "2.0", "1.5", "100", "110"),
                    # A true zero: no practitioner within reach.
                    ("01002", "0", "0", "300", "290"),
                    # Lyon is given by arrondissement: the commune is their weighted mean.
                    ("69381", "4.0", "3.0", "100", "100"),
                    ("69382", "6.0", "5.0", "300", "300"),
                    # A former code and its commune are merged by the same mean.
                    ("49069", "1.0", "1.0", "50", "50"),
                    ("49126", "3.0", "2.0", "150", "150"),
                    ("99999", "3.0", "2.0", "150", "150"),
                    # The row of units under the header, and the empty rows of the sheet.
                    (None, None, None, None, None),
                ],
            ),
        },
    )
    assert gold == {
        ("commune", "01001", 2024): (2.0, 1.5, 110),
        ("commune", "01002", 2024): (0.0, 0.0, 290),
        ("arrondissement", "69381", 2024): (4.0, 3.0, 100),
        ("arrondissement", "69382", 2024): (6.0, 5.0, 300),
        ("commune", "69123", 2024): (5.5, 4.5, 400),
        ("commune", "49126", 2024): (2.5, 1.75, 200),
        ("departement", "01", 2024): (0.5, 0.375, 400),
        ("departement", "69", 2024): (5.5, 4.5, 400),
        ("departement", "49", 2024): (2.5, 1.75, 200),
        ("region", "84", 2024): (3.0, 2.4375, 800),
        ("region", "52", 2024): (2.5, 1.75, 200),
    }, gold
    assert reasons == {"kept": 6, "out_of_cog": 1, "no_population": 1}, reasons


def main() -> None:
    check_medical_access()
    sys.stdout.write("apl ok\n")


if __name__ == "__main__":
    main()
