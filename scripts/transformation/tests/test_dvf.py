# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the sales queries on a small example with known results.

Run with `uv run scripts/transformation/tests/test_dvf.py`. DuckDB runs the same
SQL as the Databricks job: one mutation per counting rule, then the indicators.
"""

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from registry import EXCLUSIONS_SQL
from sources.dvf import GOLD_SQL, SILVER_SQL

COLUMNS = (
    "id_mutation, date_mutation, numero_disposition, nature_mutation, valeur_fonciere,"
    " code_commune, type_local, surface_reelle_bati, id_parcelle, code_nature_culture"
)
OTHER_COLUMNS = (
    "nombre_pieces_principales, lot1_numero, lot2_numero, lot3_numero, lot4_numero, lot5_numero,"
    " adresse_numero, adresse_nom_voie, code_nature_culture_speciale, surface_terrain"
)
VEFA = "Vente en l'état futur d'achèvement"
# (mutation, disposition, nature, price, commune, premises, surface, parcel, land use)
LINES = [
    # Kept: five houses in 01001, enough for a median but not for quartiles.
    ("kept-1", "1", "Vente", "200000", "01001", "Maison", "100", "A1", "S"),
    # One house listed once per land use of its parcel, sold with an outbuilding.
    ("kept-2", "1", "Vente", "160000", "01001", "Maison", "80", "A2", "S"),
    ("kept-2", "1", "Vente", "160000", "01001", "Maison", "80", "A2", "AG"),
    ("kept-2", "1", "Vente", "160000", "01001", "Dépendance", None, "A2", "S"),
    ("kept-3", "1", "Vente", "100000", "01001", "Maison", "100", "A3", "S"),
    ("kept-4", "1", "Vente", "300000", "01001", "Maison", "100", "A4", "S"),
    ("kept-5", "1", "Vente", "400000", "01001", "Maison", "100", "A5", "S"),
    # Kept: a flat in a municipal arrondissement, an off-plan flat, a former commune code.
    ("kept-6", "1", "Vente", "250000", "69381", "Appartement", "50", "B1", None),
    ("kept-7", "1", VEFA, "200000", "01001", "Appartement", "40", "A6", None),
    ("kept-8", "1", "Vente", "250000", "49069", "Maison", "100", "C1", "S"),
    # Excluded, one mutation per reason.
    ("multi_commune", "1", "Vente", "200000", "01001", "Maison", "100", "A7", "S"),
    ("multi_commune", "1", "Vente", "200000", "01002", "Maison", "100", "D1", "S"),
    ("out_of_cog", "1", "Vente", "200000", "97127", "Maison", "100", "E1", "S"),
    ("not_a_sale", "1", "Echange", "200000", "01001", "Maison", "100", "A8", "S"),
    ("multi_disposition", "1", "Vente", "200000", "01001", "Maison", "100", "A9", "S"),
    ("multi_disposition", "2", "Vente", "200000", "01001", "Maison", "100", "A9", "S"),
    ("missing_or_multiple_price", "1", "Vente", None, "01001", "Maison", "100", "A10", "S"),
    ("symbolic_price", "1", "Vente", "500", "01001", "Maison", "100", "A11", "S"),
    ("ambiguous_repeat", "1", "Vente", "200000", "01001", "Maison", "100", "A12", "S"),
    ("ambiguous_repeat", "1", "Vente", "200000", "01001", "Maison", "100", "A12", "S"),
    ("multi_unit_or_mixed", "1", "Vente", "200000", "01001", "Maison", "100", "A13", "S"),
    ("multi_unit_or_mixed", "1", "Vente", "200000", "01001", "Maison", "90", "A14", "S"),
    ("not_residential", "1", "Vente", "20000", "01001", "Dépendance", None, "A15", "S"),
    ("surface_out_of_range", "1", "Vente", "200000", "01001", "Maison", "5", "A16", "S"),
    ("price_m2_out_of_range", "1", "Vente", "10000", "01001", "Maison", "100", "A17", "S"),
]
CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    ("49069", "commune", "49126", "49126", "49", "52"),
]
EXCLUDED = {line[0] for line in LINES if not line[0].startswith("kept-")}


def main() -> None:
    database = duckdb.connect()
    typed = ", ".join(f"{name} text" for name in f"{COLUMNS}, {OTHER_COLUMNS}".split(", "))
    database.execute(f"create table rows ({typed})")
    database.executemany(
        f"insert into rows ({COLUMNS}) values (?, '2025-03-01', ?, ?, ?, ?, ?, ?, ?, ?)",  # noqa: S608
        LINES,
    )
    database.execute(
        "create table codes (source_code text, territory_level text, territory_code text,"
        " commune_code text, departement_code text, region_code text)"
    )
    database.executemany("insert into codes values (?, ?, ?, ?, ?, ?)", CODES)
    database.execute(f"create table silver as {SILVER_SQL}")
    database.execute(f"create table gold as {GOLD_SQL}")

    reasons = database.execute("select id_mutation, exclusion from silver").fetchall()
    assert {m: r for m, r in reasons if r} == {reason: reason for reason in EXCLUDED}, reasons
    counted = {reason: count for _, reason, count in database.execute(EXCLUSIONS_SQL).fetchall()}
    assert counted == {"kept": 8} | dict.fromkeys(EXCLUDED, 1), counted

    indicators = {
        row[:5]: row[5:]
        for row in database.execute(
            "select level, code, year, dwelling_type, sale_type, sales_count, median_price_m2,"
            " q25_price_m2, median_surface from gold"
        ).fetchall()
    }
    # Five sales: median published (2 000, 2 000, 1 000, 3 000, 4 000 €/m²), quartiles not.
    assert indicators["commune", "01001", 2025, "Maison", "Vente"] == (5, 2000, None, 100)
    # The arrondissement counts once at its own level and once in its commune.
    assert indicators["arrondissement", "69381", 2025, "Appartement", "Vente"][0] == 1
    assert indicators["commune", "69123", 2025, "Appartement", "Vente"] == (1, None, None, None)
    # The former code 49069 is counted in the commune that now holds it.
    assert indicators["commune", "49126", 2025, "Maison", "Vente"][0] == 1
    assert indicators["commune", "01001", 2025, "Appartement", "VEFA"][0] == 1
    # The national median comes from the six sales, not from the commune medians.
    assert indicators["national", "FR", 2025, "Maison", "Vente"][:2] == (6, 2250)
    sys.stdout.write("sales ok\n")


if __name__ == "__main__":
    main()
