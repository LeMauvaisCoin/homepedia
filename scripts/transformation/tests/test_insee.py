# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the INSEE queries on small examples with known results.

Run with `uv run scripts/transformation/tests/test_insee.py`. DuckDB runs the same
SQL as the Databricks job: the silver common to every Melodi file, then the
gold of each theme.
"""

import csv
import sys
import tempfile
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).parents[1]))
from registry import EXCLUSIONS_SQL
from sources.insee import THEMES

CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    # A former code: INSEE files never carry one, and it is not a territory.
    ("49069", "commune", "49126", "49126", "49", "52"),
]
Rows = list[tuple[str | None, ...]]
Gold = dict[tuple[str, str, int], tuple]


def gold_of(theme: str, columns: str, rows: Rows) -> tuple[Gold, dict[str, int]]:
    """Gold rows by (level, code, year), and the silver rows per exclusion reason."""
    database = duckdb.connect()
    names = [*columns.split(), "GEO", "GEO_OBJECT", "TIME_PERIOD", "OBS_VALUE"]
    # Through a file, as the job reads it: `;` separated, every column as text.
    with tempfile.NamedTemporaryFile("w", suffix=".csv", newline="") as file:
        csv.writer(file, delimiter=";").writerows([names, *rows])
        file.flush()
        database.read_csv(file.name, all_varchar=True, sep=";").create("rows")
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
    return {row[:3]: row[3:] for row in database.table("gold").fetchall()}, reasons


def main() -> None:
    income, reasons = gold_of(
        "income",
        "FILOSOFI_MEASURE",
        [
            ("MED_SL", "01001", "COM", "2023", "28270"),
            # Under statistical secrecy: the row exists, the value is empty.
            ("PR_MD60", "01001", "COM", "2023", None),
            ("MED_SL", "69381", "ARM", "2023", "30000"),
            ("PR_MD60", "69381", "ARM", "2023", "14.2"),
            ("MED_SL", "84", "REG", "2023", "26920"),
            # Not ours: another zoning, mainland instead of France, unknown and former codes.
            ("MED_SL", "69123", "BV2022", "2023", "27340"),
            ("MED_SL", "FM", "FRANCE", "2023", "24000"),
            ("MED_SL", "99999", "COM", "2023", "20000"),
            ("MED_SL", "49069", "COM", "2023", "20000"),
        ],
    )
    assert income == {
        ("commune", "01001", 2023): (28270, None),
        ("arrondissement", "69381", 2023): (30000, 14.2),
        ("region", "84", 2023): (26920, None),
    }, income
    assert reasons == {"kept": 5, "out_of_cog": 2}, reasons

    population, _ = gold_of(
        "population",
        "SEX AGE",
        [
            ("_T", "_T", "01001", "COM", "2023", "860.0"),
            ("_T", "Y_LT15", "01001", "COM", "2023", "160.8"),
            ("_T", "Y_GE80", "01001", "COM", "2023", "44.5"),
            # Not counted: one sex only, and an age band that overlaps the others.
            ("F", "_T", "01001", "COM", "2023", "422.7"),
            ("_T", "Y_LT20", "01001", "COM", "2023", "209.6"),
            ("_T", "_T", "01001", "COM", "2017", "800.0"),
            ("_T", "_T", "F", "FRANCE", "2023", "68000000"),
        ],
    )
    assert population == {
        ("commune", "01001", 2023): (860, 160.8, None, None, None, None, None, 44.5),
        ("commune", "01001", 2017): (800, None, None, None, None, None, None, None),
        ("national", "FR", 2023): (68000000, None, None, None, None, None, None, None),
    }, population

    employment, _ = gold_of(
        "employment",
        "SEX AGE EDUC EMPSTA_ENQ",
        [
            ("_T", "Y15T64", "_T", "_T", "01001", "COM", "2023", "525.6"),
            ("_T", "Y15T64", "_T", "1T2", "01001", "COM", "2023", "431.4"),
            ("_T", "Y15T64", "_T", "1", "01001", "COM", "2023", "403.4"),
            ("_T", "Y15T64", "_T", "2", "01001", "COM", "2023", "28.0"),
            # Not counted: another age band, one diploma level, one sex.
            ("_T", "Y_GE15", "_T", "1", "01001", "COM", "2023", "408.4"),
            ("_T", "Y15T64", "700_RP", "1", "01001", "COM", "2023", "31.9"),
            ("M", "Y15T64", "_T", "1", "01001", "COM", "2023", "210.0"),
        ],
    )
    assert employment == {("commune", "01001", 2023): (525.6, 431.4, 403.4, 28)}, employment

    total = ("_T",) * 6
    old = ("_T", "_T", "_T", "_T", "Y_LT1919", "_T")
    housing, _ = gold_of(
        "housing",
        "RP_MEASURE OCS TDW TSH L_STAY CARS CARPARK NOR BUILD_END NRG_SRC",
        [
            ("DWELLINGS", "_T", "_T", "_T", *total, "01001", "COM", "2023", "380.9"),
            ("DWELLINGS", "DW_MAIN", "_T", "_T", *total, "01001", "COM", "2023", "355.8"),
            ("DWELLINGS", "DW_SEC_DW_OCC", "_T", "_T", *total, "01001", "COM", "2023", "11.1"),
            ("DWELLINGS", "DW_VAC", "_T", "_T", *total, "01001", "COM", "2023", "14.1"),
            ("DWELLINGS", "_T", "1", "_T", *total, "01001", "COM", "2023", "370.8"),
            ("DWELLINGS", "_T", "2", "_T", *total, "01001", "COM", "2023", "9.1"),
            ("DWELLINGS", "DW_MAIN", "_T", "100", *total, "01001", "COM", "2023", "304.5"),
            ("DWELLINGS", "DW_MAIN", "_T", "200", *total, "01001", "COM", "2023", "49.3"),
            ("DWELLINGS", "DW_MAIN", "_T", "221", *total, "01001", "COM", "2023", "14.1"),
            # Not counted: main-residence houses, people instead of dwellings, one building age.
            ("DWELLINGS", "DW_MAIN", "1", "_T", *total, "01001", "COM", "2023", "346.7"),
            ("DWELLINGS_POPSIZE", "DW_MAIN", "_T", "_T", *total, "01001", "COM", "2023", "860"),
            ("DWELLINGS", "DW_MAIN", "_T", "_T", *old, "01001", "COM", "2023", "77.5"),
        ],
    )
    assert housing == {
        ("commune", "01001", 2023): (380.9, 355.8, 11.1, 14.1, 370.8, 9.1, 304.5, 49.3, 14.1)
    }, housing

    facilities, _ = gold_of(
        "facilities",
        "FACILITY_DOM FACILITY_SDOM FACILITY_TYPE",
        [
            ("_T", "_T", "_T", "01001", "COM", "2025", "22.0"),
            ("A", "_T", "_T", "01001", "COM", "2025", "15.0"),
            ("F", "_T", "_T", "01001", "COM", "2025", "7.0"),
            # Not counted twice: a sub-domain and a facility type of the same domain.
            ("A", "A4", "_T", "01001", "COM", "2025", "9.0"),
            ("A", "A4", "A401", "01001", "COM", "2025", "3.0"),
            ("_T", "_T", "_T", "84", "REG", "2025", "365198.0"),
        ],
    )
    assert facilities == {
        ("commune", "01001", 2025): (22, 15, 0, 0, 0, 0, 7, 0),
        # In the COG but absent from the BPE: no facility, true zeros.
        ("commune", "01002", 2025): (0, 0, 0, 0, 0, 0, 0, 0),
        ("arrondissement", "69381", 2025): (0, 0, 0, 0, 0, 0, 0, 0),
        ("region", "84", 2025): (365198, 0, 0, 0, 0, 0, 0, 0),
    }, facilities

    businesses, _ = gold_of(
        "businesses",
        "OBS_STATUS SIDE_MEASURE ACTIVITY",
        [
            ("A", "LEGAL_UNIT", "_T", "01001", "COM", "2024", "70.0"),
            ("A", "UNIT_LOC", "_T", "01001", "COM", "2024", "72.0"),
            ("A", "UNIT_LOC", "FZ", "01001", "COM", "2024", "12.0"),
            ("A", "UNIT_LOC", "KZ", "01001", "COM", "2024", "0.0"),
            # Merged by INSEE into a neighbouring commune: the row exists, without a value,
            # and the neighbour holds the total of both, which is not its own count.
            ("K", "UNIT_LOC", "_T", "01002", "COM", "2024", None),
            ("W", "UNIT_LOC", "_T", "69381", "ARM", "2024", "125.0"),
            # Not counted: legal units of one activity, and a year before the published window.
            ("A", "LEGAL_UNIT", "FZ", "01001", "COM", "2024", "11.0"),
            ("A", "UNIT_LOC", "_T", "01001", "COM", "2019", "60.0"),
        ],
    )
    assert businesses == {
        ("commune", "01001", 2024): (70, 72, None, 12, None, None, 0, None, None, None, None),
        ("commune", "01002", 2024): (None,) * 11,
        ("arrondissement", "69381", 2024): (None,) * 11,
    }, businesses

    creations, reasons = gold_of(
        "business_creations",
        "OBS_STATUS SIDE_MEASURE ACTIVITY LEGAL_FORM",
        [
            ("A", "BURE", "_T", "_T", "01001", "COM", "2025", "8.0"),
            ("A", "BURE", "_T", "10", "01001", "COM", "2025", "6.0"),
            ("A", "UNIT_LOC_BURE", "_T", "_T", "01001", "COM", "2025", "9.0"),
            # The total of two communes, held by one of them: not its own count.
            ("W", "BURE", "_T", "_T", "01002", "COM", "2025", "15.0"),
            # Not counted: another legal form, and one activity (left out of the silver).
            ("A", "BURE", "_T", "54", "01001", "COM", "2025", "1.0"),
            ("A", "BURE", "FZ", "_T", "01001", "COM", "2025", "2.0"),
            ("A", "BURE", "FZ", "_T", "FM", "FRANCE", "2025", "2.0"),
        ],
    )
    assert creations == {
        ("commune", "01001", 2025): (8, 6, 9),
        ("commune", "01002", 2025): (None, None, None),
    }, creations
    assert reasons == {"kept": 5}, reasons
    sys.stdout.write("insee ok\n")


if __name__ == "__main__":
    main()
