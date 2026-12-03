# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the consumption queries of `sources/ore.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_ore.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_consumption() -> None:
    # Column names as the job cleans them: `Conso totale (MWh)` -> `Conso_totale__MWh_`.
    header = [
        *("OPERATEUR", "FILIERE", "annee", "Code_Commune", "CODE_CATEGORIE_CONSOMMATION"),
        *("CODE_GRAND_SECTEUR", "CODE_SECTEUR_NAF2", "Nb_sites", "Conso_totale__MWh_"),
        "nombre_de_mailles_secretisees",
    ]
    home = ("RES", "RESIDENTIEL", None)
    gold, reasons = run(
        "consumption",
        {
            "rows": (
                header,
                [
                    # Two operators of one energy are summed; a hidden cell has no value.
                    # Sites are yearly averages: 274.6 + 0.6 is 275, not 274 + 0.
                    ("Enedis", "Electricité", "2025", "01001", *home, "274.6", "908.035", "0.0"),
                    ("Régie", "Electricité", "2025", "01001", *home, "0.6", "0.2", "0.0"),
                    ("Régie", "Electricité", "2025", "01001", *home, None, None, "1.0"),
                    # Residential by its category, even when the sector is unknown.
                    (
                        "GRDF",
                        "Gaz",
                        "2025",
                        "01001",
                        "RES",
                        "INCONNU",
                        None,
                        "10.0",
                        "120.5",
                        "0.0",
                    ),
                    # Not residential, and a year before the published window.
                    (
                        "Enedis",
                        "Electricité",
                        "2025",
                        "01001",
                        "ENT",
                        "TERTIAIRE",
                        "55",
                        "3.0",
                        "9",
                        "0.0",
                    ),
                    ("Enedis", "Electricité", "2020", "01001", *home, "270.0", "900.0", "0.0"),
                    # Served, everything hidden: no value, one withheld cell. No gas row: not
                    # served.
                    ("Enedis", "Electricité", "2025", "01002", *home, None, None, "1.0"),
                    # A former code is counted in the commune that now holds it.
                    ("Enedis", "Electricité", "2025", "49069", *home, "5.0", "10.0", "0.0"),
                    ("Enedis", "Electricité", "2025", "49126", *home, "7.0", "20.25", "0.0"),
                    # An arrondissement (the file before 2018) and an unknown code: not published.
                    ("Enedis", "Electricité", "2025", "69381", *home, "9.0", "9.0", "0.0"),
                    ("Enedis", "Electricité", "2025", "99999", *home, "9.0", "9.0", "0.0"),
                ],
            )
        },
    )
    values = {
        key: tuple(None if value is None else float(value) for value in row)
        for key, row in gold.items()
    }
    assert values == {
        ("commune", "01001", 2025): (275, 908.235, 1, 10, 120.5, 0),
        ("commune", "01002", 2025): (None, None, 1, None, None, None),
        ("commune", "49126", 2025): (12, 30.25, 0, None, None, None),
    }, values
    assert reasons == {"kept": 10, "out_of_cog": 1}, reasons


def main() -> None:
    check_consumption()
    sys.stdout.write("ore ok\n")


if __name__ == "__main__":
    main()
