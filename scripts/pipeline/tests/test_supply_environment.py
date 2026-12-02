# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the construction, social housing, high school, water, coastline and
land cover queries on small examples with known results.

Run with `uv run scripts/pipeline/tests/test_supply_environment.py`. DuckDB
runs the same SQL as the Databricks job.
"""

import csv
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from themes import EXCLUSIONS_SQL, THEMES

CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    ("69123", "commune", "69123", "69123", "69", "84"),
    # A former code, now part of 49126.
    ("49069", "commune", "49126", "49126", "49", "52"),
    ("49126", "commune", "49126", "49126", "49", "52"),
]
Rows = list[tuple[str | None, ...]]
Tables = dict[str, tuple[str, Rows]]


def run(theme: str, tables: Tables) -> tuple[dict, dict[str, int]]:
    """Gold rows by (level, code, year), and the silver rows per exclusion reason."""
    database = duckdb.connect()
    for view, (header, rows) in tables.items():
        # Through a file, as the job reads it: every column as text.
        with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as file:
            csv.writer(file).writerows([header.split(), *rows])
            file.flush()
            database.read_csv(file.name, all_varchar=True, header=True).create(view)
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text)"
    )
    database.executemany("insert into codes values (?, ?, ?, ?, ?, ?)", CODES)
    database.sql(THEMES[theme]["silver"]).create("silver")
    database.sql(THEMES[theme]["gold"]).create("gold")
    reasons: dict[str, int] = {}
    for _, reason, count in database.execute(EXCLUSIONS_SQL).fetchall():
        reasons[reason] = reasons.get(reason, 0) + count
    gold = {
        row[:3]: tuple(float(v) if hasattr(v, "as_tuple") else v for v in row[3:])
        for row in database.table("gold").fetchall()
    }
    return gold, reasons


def check_construction() -> None:
    header = (
        "COMM TYPE_DAU NUM_DAU ETAT_DAU DATE_REELLE_AUTORISATION"
        " NB_LGT_TOT_CREES NB_LGT_IND_CREES NB_LGT_COL_CREES"
    )
    gold, reasons = run(
        "construction",
        {
            "rows": (
                header,
                [
                    # Authorised, started and completed permissions count; a cancelled one does not.
                    ("01001", "PC", "P1", "2", "2025-03-01", "1", "1", "0"),
                    ("01001", "PC", "P2", "5", "2025-06-01", "15", "0", "15"),
                    ("01001", "PC", "P3", "6", "2025-09-01", "2", "2", "0"),
                    ("01001", "PC", "P4", "4", "2025-09-01", "40", "0", "40"),
                    # The same number under another permission type is another permission.
                    ("01001", "DP", "P1", "2", "2025-03-22", "1", "0", "1"),
                    # A former code joins its commune; years outside the window are left out.
                    ("49069", "PC", "P5", "2", "2025-01-10", "3", "3", "0"),
                    ("01001", "PC", "P6", "6", "2020-01-10", "9", "9", "0"),
                    ("01001", "PC", "P7", "2", "2026-01-10", "9", "9", "0"),
                    ("99999", "PC", "P8", "2", "2025-01-10", "9", "9", "0"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (4, 19, 3, 16, 17),
        # In the COG, without a permission that year: true zeros.
        ("commune", "01002", 2025): (0, 0, 0, 0, 0),
        ("commune", "69123", 2025): (0, 0, 0, 0, 0),
        ("commune", "49126", 2025): (1, 3, 3, 0, 0),
        ("departement", "01", 2025): (4, 19, 3, 16, 17),
        ("departement", "49", 2025): (1, 3, 3, 0, 0),
        ("region", "84", 2025): (4, 19, 3, 16, 17),
        ("region", "52", 2025): (1, 3, 3, 0, 0),
        ("national", "FR", 2025): (5, 22, 6, 16, 17),
    }, gold
    assert reasons == {"kept": 7, "cancelled": 1, "out_of_cog": 1}, reasons


def check_social_housing() -> None:
    gold, reasons = run(
        "social_housing",
        {
            "rows": (
                "DEPCOM TYPECONST_CODE CONSTRUCT QPV_CODE DPEENERGIE",
                [
                    ("01001", "I", "2005", "2", "D"),
                    ("01001", "C", "2018", "1", "F"),
                    # Without an energy label: counted, out of the labelled dwellings.
                    ("01001", "C", "1970", "2", None),
                    ("69381", "E", "2020", "2", "A"),
                    ("98735", "C", "2020", "2", "A"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (3, 1, 1, 1, 2, 1),
        # In the COG, without social housing: true zeros.
        ("commune", "01002", 2025): (0, 0, 0, 0, 0, 0),
        ("commune", "49126", 2025): (0, 0, 0, 0, 0, 0),
        ("arrondissement", "69381", 2025): (1, 0, 0, 1, 1, 0),
        ("commune", "69123", 2025): (1, 0, 0, 1, 1, 0),
        ("departement", "01", 2025): (3, 1, 1, 1, 2, 1),
        ("departement", "69", 2025): (1, 0, 0, 1, 1, 0),
        ("region", "84", 2025): (4, 1, 1, 2, 3, 1),
        ("national", "FR", 2025): (4, 1, 1, 2, 3, 1),
    }, gold
    assert reasons == {"kept": 4, "out_of_cog": 1}, reasons


def check_high_schools() -> None:
    gold, reasons = run(
        "high_schools",
        {
            "rows": (
                "annee uai secteur code_commune presents_total taux_reu_total va_reu_total",
                [
                    # Two schools: rates weighted by candidates. A value added of 0 is a value.
                    ("2025", "A", "public", "01001", "100", "90.0", "0.0"),
                    ("2025", "B", "privé sous contrat", "01001", "300", "98.0", "4.0"),
                    # No value added published: the school counts, its candidates do not weigh.
                    ("2025", "C", "public", "01002", "50", "80.0", None),
                    ("2025", "D", "public", "69381", "200", "95.5", "-2.0"),
                    ("2020", "A", "public", "01001", "100", "85.0", "1"),
                    ("2025", "E", "public", "98735", "100", "85.0", "1"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2025): (2, 1, 400, 96.0, 3.0),
        ("commune", "01002", 2025): (1, 1, 50, 80.0, None),
        ("arrondissement", "69381", 2025): (1, 1, 200, 95.5, -2.0),
        ("commune", "69123", 2025): (1, 1, 200, 95.5, -2.0),
    }, gold
    assert reasons == {"kept": 5, "out_of_cog": 1}, reasons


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
    check_construction()
    check_social_housing()
    check_high_schools()
    check_water()
    check_coastline()
    check_land_cover()
    sys.stdout.write("supply and environment ok\n")


if __name__ == "__main__":
    main()
