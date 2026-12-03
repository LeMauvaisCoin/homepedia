# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the fibre queries of `sources/arcep.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_arcep.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_fibre() -> None:
    gold, reasons = run(
        "fibre",
        {
            "rows": (
                "INSEE_COM Locaux ftth couv",
                [
                    # The number of premises is an estimate: decimals, rounded once summed.
                    ("01001", "432.400000000000000", "423.000000000000000", "95"),
                    ("01002", "10.400000000000000", "0.000000000000000", "0"),
                    ("69381", "100.000000000000000", "90.000000000000000", "80"),
                    ("69382", "200.000000000000000", "200.000000000000000", "95"),
                    ("97801", "24521.000000000000000", "16954.000000000000000", "50"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (432, 423),
        ("commune", "01002", 2026): (10, 0),
        ("arrondissement", "69381", 2026): (100, 90),
        ("arrondissement", "69382", 2026): (200, 200),
        ("commune", "69123", 2026): (300, 290),
        # 432.4 + 10.4 is 443, not 432 + 10.
        ("departement", "01", 2026): (443, 423),
        ("departement", "69", 2026): (300, 290),
        ("region", "84", 2026): (743, 713),
        ("national", "FR", 2026): (743, 713),
    }, gold
    assert reasons == {"kept": 4, "out_of_cog": 1}, reasons


def main() -> None:
    check_fibre()
    sys.stdout.write("arcep ok\n")


if __name__ == "__main__":
    main()
