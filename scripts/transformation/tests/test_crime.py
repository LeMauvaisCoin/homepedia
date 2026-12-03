# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the crime queries of `sources/crime.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_crime.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_crime() -> None:
    gold, reasons = run(
        "crime",
        {
            "rows": (
                "CODGEO_2026 annee indicateur unite_de_compte nombre est_diffuse insee_pop"
                " insee_log",
                [
                    (
                        "01001",
                        "2025",
                        "Cambriolages de logement",
                        "Infraction",
                        "4",
                        "diff",
                        "767",
                        "350",
                    ),
                    # A true zero, and a count the ministry does not publish.
                    ("01001", "2025", "Vols avec armes", "Infraction", "0", "diff", "767", "350"),
                    (
                        "01001",
                        "2025",
                        "Violences sexuelles",
                        "Victime",
                        "NA",
                        "ndiff",
                        "767",
                        "350",
                    ),
                    # An accent, an apostrophe, and two indicators that start alike.
                    ("01001", "2025", "Vols de véhicule", "Véhicule", "2", "diff", "767", "350"),
                    (
                        "01001",
                        "2025",
                        "Vols d'accessoires sur véhicules",
                        "Véhicule",
                        "3",
                        "diff",
                        "767",
                        "350",
                    ),
                    (
                        "01001",
                        "2025",
                        "Usage de stupéfiants",
                        "Mis en cause",
                        "7",
                        "diff",
                        "767",
                        "350",
                    ),
                    (
                        "01001",
                        "2025",
                        "Usage de stupéfiants (AFD)",
                        "Mis en cause",
                        "5",
                        "diff",
                        "767",
                        "350",
                    ),
                    # Not published: a year before the window, and an unknown commune.
                    (
                        "01001",
                        "2020",
                        "Cambriolages de logement",
                        "Infraction",
                        "9",
                        "diff",
                        "760",
                        "349",
                    ),
                    (
                        "99999",
                        "2025",
                        "Cambriolages de logement",
                        "Infraction",
                        "1",
                        "diff",
                        "10",
                        "5",
                    ),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (
            *(767, 350, None, None, None, 0, None, None, 4, 2, None, 3),
            *(None, None, None, 7, 5),
        )
    }, gold
    assert reasons == {"kept": 8, "out_of_cog": 1}, reasons


def main() -> None:
    check_crime()
    sys.stdout.write("crime ok\n")


if __name__ == "__main__":
    main()
