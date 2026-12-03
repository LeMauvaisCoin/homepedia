# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the social housing queries of `sources/rpls.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_rpls.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import CODES, run


def check_social_housing() -> None:
    gold, reasons = run(
        "social_housing",
        {
            "rows": (
                "DEPCOM TYPECONST_CODE CONSTRUCT QPV_CODE DPEENERGIE",
                [
                    ("01001", "I", "2005", "2", "D"),
                    ("01001", "C", "2018", "1", "F"),
                    # Without an energy label: counted, out of the labelled dwellings.
                    ("01001", "C", "1970", "2", None),
                    ("69381", "E", "2020", "2", "A"),
                    ("98735", "C", "2020", "2", "A"),
                ],
            )
        },
        # One arrondissement of Lyon is enough: every territory has a row, even empty.
        [code for code in CODES if code[0] != "69382"],
    )
    assert gold == {
        ("commune", "01001", 2025): (3, 1, 1, 1, 2, 1),
        # In the COG, without social housing: true zeros.
        ("commune", "01002", 2025): (0, 0, 0, 0, 0, 0),
        ("commune", "49126", 2025): (0, 0, 0, 0, 0, 0),
        ("arrondissement", "69381", 2025): (1, 0, 0, 1, 1, 0),
        ("commune", "69123", 2025): (1, 0, 0, 1, 1, 0),
        ("departement", "01", 2025): (3, 1, 1, 1, 2, 1),
        ("departement", "69", 2025): (1, 0, 0, 1, 1, 0),
        ("region", "84", 2025): (4, 1, 1, 2, 3, 1),
        ("national", "FR", 2025): (4, 1, 1, 2, 3, 1),
    }, gold
    assert reasons == {"kept": 4, "out_of_cog": 1}, reasons


def main() -> None:
    check_social_housing()
    sys.stdout.write("rpls ok\n")


if __name__ == "__main__":
    main()
