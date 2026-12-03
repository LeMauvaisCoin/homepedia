# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2", "openpyxl==3.1.5"]
# ///
"""Self-check of the crime, schools, medical access, fibre, radon and condominium
queries on small examples with known results, and of the two file readers of the job.

Run with `uv run scripts/pipeline/tests/test_services.py`. DuckDB runs the
same SQL as the Databricks job.
"""

import csv
import struct
import sys
import tempfile
from pathlib import Path

import duckdb
import openpyxl

sys.path.insert(0, str(Path(__file__).parents[1]))
from job import dbf_rows, sheet_rows
from themes import EXCLUSIONS_SQL, THEMES

CODES = [
    ("01001", "commune", "01001", "01001", "01", "84"),
    ("01002", "commune", "01002", "01002", "01", "84"),
    ("69381", "arrondissement", "69381", "69123", "69", "84"),
    ("69382", "arrondissement", "69382", "69123", "69", "84"),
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
    return {row[:3]: row[3:] for row in database.table("gold").fetchall()}, reasons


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


def check_schools() -> None:
    gold, reasons = run(
        "primary_schools",
        {
            "rows": (
                "rentree_scolaire code_insee_de_la_commune uai secteur ips",
                [
                    ("2024-2025", "01001", "A", "public", "95.5"),
                    ("2024-2025", "01001", "B", "privé sous contrat", "120.5"),
                    # `NS`: too few pupils for an IPS. The school still counts.
                    ("2024-2025", "01001", "C", "public", "NS"),
                    ("2024-2025", "01002", "D", "public", "NS"),
                    # An arrondissement also counts in its commune, a former code in its commune.
                    ("2024-2025", "69381", "E", "public", "110.0"),
                    ("2024-2025", "49069", "F", "public", "100.0"),
                    ("2023-2024", "01001", "A", "public", "94.0"),
                    ("2024-2025", "98815", "G", "public", "90.0"),
                ],
            )
        },
    )
    values = {
        key: tuple(None if value is None else float(value) for value in row)
        for key, row in gold.items()
    }
    assert values == {
        ("commune", "01001", 2024): (3, 2, 2, 108.0, 95.5, 120.5),
        ("commune", "01002", 2024): (1, 1, 0, None, None, None),
        ("arrondissement", "69381", 2024): (1, 1, 1, 110.0, 110.0, 110.0),
        ("commune", "69123", 2024): (1, 1, 1, 110.0, 110.0, 110.0),
        ("commune", "49126", 2024): (1, 1, 1, 100.0, 100.0, 100.0),
        ("commune", "01001", 2023): (1, 1, 1, 94.0, 94.0, 94.0),
    }, values
    assert reasons == {"kept": 7, "out_of_cog": 1}, reasons
    assert THEMES["middle_schools"]["gold"] == THEMES["primary_schools"]["gold"]


def check_medical_access() -> None:
    header = "code apl apl_under_65 standardized_population population"
    none: Rows = []
    gold, reasons = run(
        "medical_access",
        {
            "apl_2022": (header, none),
            "apl_2023": (header, none),
            "apl_2024": (
                header,
                [
                    ("01001", "2.0", "1.5", "100", "110"),
                    # A true zero: no practitioner within reach.
                    ("01002", "0", "0", "300", "290"),
                    # Lyon is given by arrondissement: the commune is their weighted mean.
                    ("69381", "4.0", "3.0", "100", "100"),
                    ("69382", "6.0", "5.0", "300", "300"),
                    # A former code and its commune are merged by the same mean.
                    ("49069", "1.0", "1.0", "50", "50"),
                    ("49126", "3.0", "2.0", "150", "150"),
                    ("99999", "3.0", "2.0", "150", "150"),
                    # The row of units under the header, and the empty rows of the sheet.
                    (None, None, None, None, None),
                ],
            ),
        },
    )
    assert gold == {
        ("commune", "01001", 2024): (2.0, 1.5, 110),
        ("commune", "01002", 2024): (0.0, 0.0, 290),
        ("arrondissement", "69381", 2024): (4.0, 3.0, 100),
        ("arrondissement", "69382", 2024): (6.0, 5.0, 300),
        ("commune", "69123", 2024): (5.5, 4.5, 400),
        ("commune", "49126", 2024): (2.5, 1.75, 200),
        ("departement", "01", 2024): (0.5, 0.375, 400),
        ("departement", "69", 2024): (5.5, 4.5, 400),
        ("departement", "49", 2024): (2.5, 1.75, 200),
        ("region", "84", 2024): (3.0, 2.4375, 800),
        ("region", "52", 2024): (2.5, 1.75, 200),
    }, gold
    assert reasons == {"kept": 6, "out_of_cog": 1}, reasons


def check_fibre() -> None:
    gold, reasons = run(
        "fibre",
        {
            "rows": (
                "INSEE_COM Locaux ftth couv",
                [
                    # The number of premises is an estimate: decimals, rounded once summed.
                    ("01001", "432.400000000000000", "423.000000000000000", "95"),
                    ("01002", "10.400000000000000", "0.000000000000000", "0"),
                    ("69381", "100.000000000000000", "90.000000000000000", "80"),
                    ("69382", "200.000000000000000", "200.000000000000000", "95"),
                    ("97801", "24521.000000000000000", "16954.000000000000000", "50"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (432, 423),
        ("commune", "01002", 2026): (10, 0),
        ("arrondissement", "69381", 2026): (100, 90),
        ("arrondissement", "69382", 2026): (200, 200),
        ("commune", "69123", 2026): (300, 290),
        # 432.4 + 10.4 is 443, not 432 + 10.
        ("departement", "01", 2026): (443, 423),
        ("departement", "69", 2026): (300, 290),
        ("region", "84", 2026): (743, 713),
        ("national", "FR", 2026): (743, 713),
    }, gold
    assert reasons == {"kept": 4, "out_of_cog": 1}, reasons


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


def check_readers() -> None:
    """A sheet is read under the given names from the given row; a dBASE table as text."""
    with tempfile.TemporaryDirectory() as directory:
        book = openpyxl.Workbook()
        sheet = book.create_sheet("APL 2024")
        for row in (["A title"], [], ["Code", "Name", "APL"], ["01001", "Abergement", 1.953]):
            sheet.append(row)
        # Without the extension, as the job downloads it.
        path = Path(directory) / "download"
        book.save(path)
        source = {"sheet": "APL 2024", "skip": 3, "columns": ["code", "name"]}
        assert list(sheet_rows(path, source)) == [["code", "name"], ("01001", "Abergement")]

        # A 4-byte name and a 6-byte code in Latin-1; the first record is flagged deleted.
        fields = [(b"NOM", 4), (b"INSEE", 6)]
        header = 32 + 32 * len(fields) + 1
        table = struct.pack("<4xIHH20x", 2, header, 1 + sum(size for _, size in fields))
        for name, size in fields:
            table += name.ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([size]) + b"\0" * 15
        table += b"\r" + b"*Old 99999 " + " Èze 06059 ".encode("latin-1")
        path = Path(directory) / "communes.dbf"
        path.write_bytes(table)
        assert list(dbf_rows(path, "latin-1")) == [["NOM", "INSEE"], ["Èze", "06059"]]


def main() -> None:
    check_crime()
    check_schools()
    check_medical_access()
    check_fibre()
    check_radon()
    check_condominiums()
    check_readers()
    sys.stdout.write("services ok\n")


if __name__ == "__main__":
    main()
