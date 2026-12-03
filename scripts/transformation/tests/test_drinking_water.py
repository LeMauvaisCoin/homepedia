# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the water queries of `sources/drinking_water.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_drinking_water.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_water() -> None:
    gold, reasons = run(
        "water",
        {
            "networks": (
                "inseecommune quartier cdreseau",
                [
                    ("01001", "-", "N1"),
                    # One network listed for two districts of a commune counts once.
                    ("01002", "nord", "N1"),
                    ("01002", "sud", "N1"),
                    ("01002", "-", "N2"),
                    # A former code joins its commune; a network without a sample still counts.
                    ("49069", "-", "N3"),
                    ("97701", "-", "N1"),
                ],
            ),
            "samples": (
                "cdreseau referenceprel plvconformitebacterio plvconformitechimique",
                [
                    ("N1", "S1", "C", "C"),
                    ("N1", "S2", "N", "C"),
                    # Not measured (S) is not a failure; a derogation is counted apart.
                    ("N1", "S3", "S", "D"),
                    ("N2", "S4", "C", "N"),
                    # A sample taken upstream is listed for each network it feeds:
                    # in a commune served by two of them, it counts once.
                    ("N1", "S4", "C", "N"),
                    ("N2", "S2", "N", "C"),
                    ("N2", "S3", "S", "D"),
                ],
            ),
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (1, 4, 1, 1, 1),
        ("commune", "01002", 2025): (2, 4, 1, 1, 1),
        ("commune", "49126", 2025): (1, 0, 0, 0, 0),
    }, gold
    assert reasons == {"kept": 12, "out_of_cog": 4}, reasons


def main() -> None:
    check_water()
    sys.stdout.write("drinking_water ok\n")


if __name__ == "__main__":
    main()
