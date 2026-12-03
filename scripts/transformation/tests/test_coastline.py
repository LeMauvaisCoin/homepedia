# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the coastline queries of `sources/coastline.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_coastline.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_coastline() -> None:
    history = "[{'numero_decret': '2023_698', 'url_decret': 'https://x/JORFTEXT000047911613'},"
    gold, reasons = run(
        "coastline",
        {
            "rows": (
                "code_commune is_currently_active trait_de_cote_historique",
                [
                    ("01001", "True", history + " {'numero_decret': '2026_95'}]"),
                    ("98735", "True", "[{'numero_decret': '2026_95'}]"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (True, 2023),
        ("commune", "01002", 2026): (False, None),
        ("commune", "69123", 2026): (False, None),
        ("commune", "49126", 2026): (False, None),
    }, gold
    assert reasons == {"kept": 1, "out_of_cog": 1}, reasons


def main() -> None:
    check_coastline()
    sys.stdout.write("coastline ok\n")


if __name__ == "__main__":
    main()
