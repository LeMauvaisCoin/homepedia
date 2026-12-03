# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the land cover queries of `sources/corine.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_corine.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import run


def check_land_cover() -> None:
    # Column names as the job cleans them: accents and spaces become `_`.
    header = (
        "Code_Insee_de_la_commune Mill_sime Base_de_donn_es______label"
        " Superficie_du_poste_1___Territoires_artificialis_s__en_ha_"
        " Superficie_du_poste_2___Territoires_agricoles__en_ha_"
        " Superficie_du_poste_3___For_ts_et_milieux_semi_naturels__en_ha_"
        " Superficie_du_poste_4___Zones_humides__en_ha_"
        " Superficie_du_poste_5___Surfaces_en_eau__en_ha_"
    )
    units: tuple[str | None, ...] = ("n/a", "n/a", "ha", "ha", "ha", "ha", "ha", "ha")
    gold, reasons = run(
        "land_cover",
        {
            "mainland": (
                header,
                [
                    # The rows of types and units under the header are not data.
                    ("cog_commune_2010", "annee", "texte", *("nombre",) * 5),
                    units,
                    (
                        "01001",
                        "2018",
                        "CLC 2018",
                        "57.631792717",
                        "1131.2760986",
                        "376.5",
                        "0",
                        "0",
                    ),
                    # A commune of 2010 since merged adds to the commune that holds it.
                    ("49069", "2018", "CLC 2018", "10.004", "20", "0", "0", "1.5"),
                    ("49126", "2018", "CLC 2018", "5.004", "30", "0", "0", "0"),
                    # An earlier vintage stays in the silver.
                    ("01001", "2012", "CLC 2012 révisée", "50", "1140", "376.5", "0", "0"),
                    ("60455", "2018", "CLC 2018", "1", "1", "1", "1", "1"),
                ],
            ),
            "overseas": (
                header + " Superficie_du_poste_9___Pas_de_donn_e__en_ha_",
                [("NUM_COM", "ANNEE", "base", *(f"CLC_{n}" for n in (1, 2, 3, 4, 5, 9)))],
            ),
        },
    )
    assert gold == {
        ("commune", "01001", 2018): (57.63, 1131.28, 376.5, 0, 0),
        ("commune", "49126", 2018): (15.01, 50, 0, 0, 1.5),
        ("departement", "01", 2018): (57.63, 1131.28, 376.5, 0, 0),
        ("departement", "49", 2018): (15.01, 50, 0, 0, 1.5),
        ("region", "84", 2018): (57.63, 1131.28, 376.5, 0, 0),
        ("region", "52", 2018): (15.01, 50, 0, 0, 1.5),
        ("national", "FR", 2018): (72.64, 1181.28, 376.5, 0, 1.5),
    }, gold
    assert reasons == {"kept": 4, "out_of_cog": 1}, reasons

    # Overseas land with no data (class 9): the commune and every level that
    # holds it are left out, not published as zero hectares.
    overseas = header + " Superficie_du_poste_9___Pas_de_donn_e__en_ha_"
    gold, reasons = run(
        "land_cover",
        {
            "mainland": (
                header,
                [
                    ("49126", "2018", "CLC 2018", "5", "30", "0", "0", "0"),
                    # Covered, but its department holds 01002: the department is left out.
                    ("01001", "2018", "CLC 2018", "1", "2", "0", "0", "0"),
                ],
            ),
            "overseas": (
                overseas,
                [
                    ("NUM_COM", "ANNEE", "base", *(f"CLC_{n}" for n in (1, 2, 3, 4, 5, 9))),
                    ("01002", "2018", "CLC 2018", "0", "0", "0", "0", "0", "446536.6"),
                    # A negative class 9 is a source error, not land: the commune counts.
                    ("69123", "2018", "CLC 2018", "3381.1", "0", "0", "0", "0", "-250313.45"),
                ],
            ),
        },
    )
    assert gold == {
        ("commune", "01001", 2018): (1, 2, 0, 0, 0),
        ("commune", "49126", 2018): (5, 30, 0, 0, 0),
        ("commune", "69123", 2018): (3381.1, 0, 0, 0, 0),
        ("departement", "49", 2018): (5, 30, 0, 0, 0),
        ("departement", "69", 2018): (3381.1, 0, 0, 0, 0),
        ("region", "52", 2018): (5, 30, 0, 0, 0),
    }, gold
    assert reasons == {"kept": 3, "not_covered": 1}, reasons


def main() -> None:
    check_land_cover()
    sys.stdout.write("corine ok\n")


if __name__ == "__main__":
    main()
