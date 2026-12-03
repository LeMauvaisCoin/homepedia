# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the condominium queries of `sources/rnic.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_rnic.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_condominiums() -> None:
    gold, reasons = run(
        "condominiums",
        {
            "rows": (
                "numero_immatriculation code_officiel_arrondissement_commune commune"
                " nombre_total_lots nombre_lots_habitation periode_construction type_syndic"
                " mandat_en_cours",
                [
                    ("A1", "01001", "01001", "7", "4", "Avant 1949", "bénévole", "Mandat en cours"),
                    # The other spelling of the period, a large condominium, no manager.
                    (
                        "A2",
                        "01001",
                        "01001",
                        "90",
                        "60",
                        "AVANT_1949",
                        None,
                        "Pas de mandat en cours",
                    ),
                    # A registration repeated in the extract counts once.
                    (
                        "A2",
                        "01001",
                        "01001",
                        "90",
                        "60",
                        "AVANT_1949",
                        None,
                        "Pas de mandat en cours",
                    ),
                    (
                        "A3",
                        "69381",
                        "69381",
                        "12",
                        "10",
                        "De 1949 à 1974",
                        "professionnel",
                        "Mandat expiré sans successeur déclaré",
                    ),
                    # `commune` fills a missing official code; a former code joins its commune.
                    # An expired mandate is not a current one, even with a declared successor.
                    (
                        "A4",
                        None,
                        "49069",
                        "3",
                        "2",
                        None,
                        None,
                        "Mandat expiré avec successeur déclaré",
                    ),
                    ("A5", None, None, "3", "2", None, None, "Mandat en cours"),
                    ("A6", "98735", "98735", "3", "2", None, None, "Mandat en cours"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (2, 64, 1, 2, 1),
        # In the COG, without a registration: true zeros.
        ("commune", "01002", 2026): (0, 0, 0, 0, 0),
        ("arrondissement", "69381", 2026): (1, 10, 0, 0, 1),
        ("arrondissement", "69382", 2026): (0, 0, 0, 0, 0),
        ("commune", "69123", 2026): (1, 10, 0, 0, 1),
        ("commune", "49126", 2026): (1, 2, 0, 0, 1),
        ("departement", "01", 2026): (2, 64, 1, 2, 1),
        ("departement", "69", 2026): (1, 10, 0, 0, 1),
        ("departement", "49", 2026): (1, 2, 0, 0, 1),
        ("region", "84", 2026): (3, 74, 1, 2, 2),
        ("region", "52", 2026): (1, 2, 0, 0, 1),
        ("national", "FR", 2026): (4, 76, 1, 2, 3),
    }, gold
    assert reasons == {"kept": 4, "duplicate": 1, "missing_commune": 1, "out_of_cog": 1}, reasons


def main() -> None:
    check_condominiums()
    sys.stdout.write("rnic ok\n")


if __name__ == "__main__":
    main()
