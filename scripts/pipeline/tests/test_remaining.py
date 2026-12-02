# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2", "openpyxl==3.1.5"]
# ///
"""Self-check of the address and health establishment queries on small examples
with known results, and of the reader of files without a header.

Run with `uv run scripts/pipeline/tests/test_remaining.py`. DuckDB runs the
same SQL as the Databricks job.
"""

import sys
import tempfile
from pathlib import Path

from test_services import run

sys.path.insert(0, str(Path(__file__).parents[1]))
from job import record_rows


def check_addresses() -> None:
    gold, reasons = run(
        "addresses",
        {
            "rows": (
                "id id_fantoir code_insee certification_commune",
                [
                    ("01001_0010_00001", "01001_0010", "01001", "1"),
                    # The same address given twice, with two positions: counted once.
                    ("01001_0010_00001", "01001_0010", "01001", "1"),
                    ("01001_0010_00002_bis", "01001_0010", "01001", "0"),
                    # A street without a FANTOIR identifier.
                    ("01001_ab12cd_00001", None, "01001", "0"),
                    ("69381_0100_00001", "69381_0100", "69381", "1"),
                    # The same street name in the next arrondissement: another street.
                    ("69382_0100_00001", "69382_0100", "69382", "0"),
                    # A former commune, now part of 49126.
                    ("49069_0020_00001", "49069_0020", "49069", "1"),
                    ("97801_0001_00001", "97801_0001", "97801", "1"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (3, 2, 1),
        ("arrondissement", "69381", 2026): (1, 1, 1),
        ("arrondissement", "69382", 2026): (1, 1, 0),
        ("commune", "69123", 2026): (2, 2, 1),
        ("commune", "49126", 2026): (1, 1, 1),
        ("departement", "01", 2026): (3, 2, 1),
        ("departement", "69", 2026): (2, 2, 1),
        ("departement", "49", 2026): (1, 1, 1),
        ("region", "84", 2026): (5, 4, 2),
        ("region", "52", 2026): (1, 1, 1),
        ("national", "FR", 2026): (6, 5, 3),
    }, gold
    assert reasons == {"kept": 5, "out_of_cog": 1}, reasons


def check_health_facilities() -> None:
    gold, reasons = run(
        "health_facilities",
        {
            "rows": (
                "nofinesset commune departement categetab categagretab",
                [
                    ("010000024", "001", "01", "355", "1102"),
                    ("010000032", "001", "01", "620", "3201"),
                    # Another shop of medical goods: not a pharmacy.
                    ("010000040", "001", "01", "690", "3201"),
                    ("010000057", "002", "01", "611", "3101"),
                    ("690000011", "381", "69", "124", "2206"),
                    ("690000029", "382", "69", "500", "4401"),
                    # Guadeloupe is written 9A, Wallis-et-Futuna 9J: neither is in the example COG.
                    ("970000011", "101", "9A", "620", "3201"),
                    ("980000011", "613", "9J", "355", "1102"),
                ],
            )
        },
    )
    assert gold == {
        ("commune", "01001", 2026): (3, 1, 1, 0, 0, 0),
        ("commune", "01002", 2026): (1, 0, 0, 1, 0, 0),
        ("arrondissement", "69381", 2026): (1, 0, 0, 0, 1, 0),
        ("arrondissement", "69382", 2026): (1, 0, 0, 0, 0, 1),
        ("commune", "69123", 2026): (2, 0, 0, 0, 1, 1),
        ("departement", "01", 2026): (4, 1, 1, 1, 0, 0),
        ("departement", "69", 2026): (2, 0, 0, 0, 1, 1),
        ("region", "84", 2026): (6, 1, 1, 1, 1, 1),
        ("national", "FR", 2026): (6, 1, 1, 1, 1, 1),
    }, gold
    assert reasons == {"kept": 6, "out_of_cog": 2}, reasons


def check_record_reader() -> None:
    lines = [
        "finess;etalab;98;2026-05-12",
        # A quotation mark is part of the name, and the fields past the names are dropped.
        'structureet;010000024;CH "LE BOURG";001;01;extra',
        "geolocalisation;010000024;870215.7;6571590.5",
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".csv", encoding="utf-8") as file:
        file.write("\n".join(lines) + "\n")
        file.flush()
        source = {"records": "structureet", "columns": ["id", "name", "commune", "departement"]}
        rows = list(record_rows(Path(file.name), source))
    assert rows == [
        ["id", "name", "commune", "departement"],
        ["010000024", 'CH "LE BOURG"', "001", "01"],
    ], rows


def main() -> None:
    check_addresses()
    check_health_facilities()
    check_record_reader()
    sys.stdout.write("remaining sources ok\n")


if __name__ == "__main__":
    main()
