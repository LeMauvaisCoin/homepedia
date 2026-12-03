# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the risks queries of `sources/gaspar.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_gaspar.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import PARIS_CODES, connect, exclusions


def check_risks() -> None:
    database = connect(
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
        PARIS_CODES,
    )
    reasons = exclusions(database)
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
    check_risks()
    sys.stdout.write("gaspar ok\n")


if __name__ == "__main__":
    main()
