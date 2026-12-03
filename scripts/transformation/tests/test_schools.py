# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the school queries of `sources/schools.py` (primary, middle and high
schools) on small examples with known results.

Run with `uv run scripts/transformation/tests/test_schools.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import THEMES, run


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


def main() -> None:
    check_schools()
    check_high_schools()
    sys.stdout.write("schools ok\n")


if __name__ == "__main__":
    main()
