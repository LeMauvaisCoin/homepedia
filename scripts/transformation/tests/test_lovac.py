# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of the vacancy queries of `sources/lovac.py` on small examples with
known results.

Run with `uv run scripts/transformation/tests/test_lovac.py`. DuckDB runs the same
SQL as the Databricks job.
"""

import sys

from helpers import CODES, run


def check_vacancy() -> None:
    vintages = range(20, 27)
    header = ["CODGEO_26"]
    for vintage in vintages:
        stock = [f"ff_pp_total_{vintage}"] if vintage < 26 else []
        header += [*stock, f"pp_vacant_{vintage}", f"pp_vacant_plus_2ans_{vintage}"]

    def commune(code: str, by_vintage: dict[int, tuple[str, str, str]]) -> tuple[str, ...]:
        """A row of the file: (stock, vacant, vacant for two years) per vintage, else 0."""
        cells = [code]
        for vintage in vintages:
            stock, vacant, long_vacant = by_vintage.get(vintage, ("0", "0", "0"))
            cells += [*([stock] if vintage < 26 else []), vacant, long_vacant]
        return tuple(cells)

    gold, reasons = run(
        "vacancy",
        {
            "rows": (
                header,
                [
                    # `s` is statistical secrecy; the 2026 vintage has no stock.
                    commune("01001", {25: ("361", "s", "s"), 26: ("", "16", "s")}),
                    # Lyon is given by arrondissement: the commune is their sum, unless one is
                    # secret.
                    commune("69381", {25: ("100", "10", "4"), 26: ("", "12", "s")}),
                    commune("69382", {25: ("200", "30", "6"), 26: ("", "8", "3")}),
                    commune("97127", {25: ("13991", "0", "0")}),
                    # Restored on 1 January 2024: no count before the 2025 vintage, and a
                    # count the file does give for an earlier one is kept.
                    commune("85165", {23: ("s", "16", "s"), 25: ("548", "33", "18")}),
                ],
            )
        },
        [*CODES, ("85165", "commune", "85165", "85165", "85", "52", "2024-01-01")],
    )
    recent = {key: value for key, value in gold.items() if key[2] >= 2025}
    assert recent == {
        ("commune", "01001", 2025): (361, None, None),
        ("commune", "01001", 2026): (None, 16, None),
        ("arrondissement", "69381", 2025): (100, 10, 4),
        ("arrondissement", "69381", 2026): (None, 12, None),
        ("arrondissement", "69382", 2025): (200, 30, 6),
        ("arrondissement", "69382", 2026): (None, 8, 3),
        ("commune", "69123", 2025): (300, 40, 10),
        ("commune", "69123", 2026): (None, 20, None),
        ("commune", "85165", 2025): (548, 33, 18),
        ("commune", "85165", 2026): (None, 0, 0),
    }, recent
    assert gold["commune", "85165", 2024] == (None, None, None), gold
    assert gold["commune", "85165", 2023] == (None, 16, None), gold
    # A true zero stays a zero, and only the last five vintages are published.
    assert gold["commune", "01001", 2024] == (0, 0, 0), gold
    assert min(year for _, _, year in gold) == 2022, gold
    assert reasons == {"kept": 28, "out_of_cog": 7}, reasons


def main() -> None:
    check_vacancy()
    sys.stdout.write("lovac ok\n")


if __name__ == "__main__":
    main()
