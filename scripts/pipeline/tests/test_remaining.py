# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2", "openpyxl==3.1.5"]
# ///
"""Self-check of the address queries on a small example with known results.

Run with `uv run scripts/pipeline/tests/test_remaining.py`. DuckDB runs the
same SQL as the Databricks job.
"""

import sys

from test_services import run


def check_addresses() -> None:
    gold, reasons = run(
        "addresses",
        {
            "rows": (
                "id id_fantoir code_insee certification_commune",
                [
                    ("01001_0010_00001", "01001_0010", "01001", "1"),
                    # The same address given twice, with two positions: counted once.
                    ("01001_0010_00001", "01001_0010", "01001", "1"),
                    ("01001_0010_00002_bis", "01001_0010", "01001", "0"),
                    # A street without a FANTOIR identifier.
                    ("01001_ab12cd_00001", None, "01001", "0"),
                    ("69381_0100_00001", "69381_0100", "69381", "1"),
                    # The same street name in the next arrondissement: another street.
                    ("69382_0100_00001", "69382_0100", "69382", "0"),
                    # A former commune, now part of 49126.
                    ("49069_0020_00001", "49069_0020", "49069", "1"),
                    ("97801_0001_00001", "97801_0001", "97801", "1"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (3, 2, 1),
        ("arrondissement", "69381", 2026): (1, 1, 1),
        ("arrondissement", "69382", 2026): (1, 1, 0),
        ("commune", "69123", 2026): (2, 2, 1),
        ("commune", "49126", 2026): (1, 1, 1),
        ("departement", "01", 2026): (3, 2, 1),
        ("departement", "69", 2026): (2, 2, 1),
        ("departement", "49", 2026): (1, 1, 1),
        ("region", "84", 2026): (5, 4, 2),
        ("region", "52", 2026): (1, 1, 1),
        ("national", "FR", 2026): (6, 5, 3),
    }, gold
    assert reasons == {"kept": 5, "out_of_cog": 1}, reasons


def main() -> None:
    check_addresses()
    sys.stdout.write("remaining sources ok\n")


if __name__ == "__main__":
    main()
