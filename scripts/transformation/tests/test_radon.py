# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the radon queries of `sources/radon.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_radon.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import CODES, run


def check_radon() -> None:
    # Two communes of Mayotte, for this check only: other themes give every commune a row.
    CODES.extend(
        [
            ("97605", "commune", "97605", "97605", "976", "06"),
            ("97616", "commune", "97616", "97616", "976", "06"),
        ]
    )
    gold, reasons = run(
        "radon",
        {
            "rows": (
                "insee_com classe_potentiel nom_comm",
                [
                    # The file drops the leading zero.
                    ("1001", "1", "a"),
                    # A code given twice keeps its highest class.
                    ("01002", "2", "b"),
                    ("01002", "3", "b"),
                    ("69381", "1", "c"),
                    # A class is not merged: the former code is excluded, its commune keeps its own.
                    ("49069", "3", "d"),
                    ("49126", "1", "e"),
                    ("98735", "1", "f"),
                    # The file gives Sada the code of Chiconi: each keeps its own row.
                    ("97605", "3", "chiconi"),
                    ("97605", "3", "sada"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2019): (1,),
        ("commune", "01002", 2019): (3,),
        ("arrondissement", "69381", 2019): (1,),
        ("commune", "49126", 2019): (1,),
        ("commune", "97605", 2019): (3,),
        ("commune", "97616", 2019): (3,),
    }, gold
    assert reasons == {"kept": 7, "former_code": 1, "out_of_cog": 1}, reasons
    del CODES[-2:]


def main() -> None:
    check_radon()
    sys.stdout.write("radon ok\n")


if __name__ == "__main__":
    main()
