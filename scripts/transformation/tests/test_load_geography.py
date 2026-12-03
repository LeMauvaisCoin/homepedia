# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "psycopg[binary]==3.3.5", "pyarrow==22.0.0"]
# ///
"""Self-check of the former commune code resolution, on the cases found in LEM-6.

Run with `uv run scripts/transformation/tests/test_load_geography.py`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from load_geography import resolve_aliases, restorations


def move(date: str, before: str, after: str, mod: str = "32") -> dict[str, str]:
    return {
        "MOD": mod,
        "DATE_EFF": date,
        "TYPECOM_AV": "COM",
        "COM_AV": before,
        "TYPECOM_AP": "COM",
        "COM_AP": after,
    }


def main() -> None:
    active = {"44180", "09277", "09342", "49126", "25390", "01001", "01002", "60054", "60694"}
    movements = [
        # A chain folded within one day.
        move("2018-01-01", "49144", "44225"),
        move("2018-01-01", "44225", "44180"),
        # A split that keeps its code: 09277 stays itself.
        move("1949-01-01", "09277", "09277"),
        move("1949-01-01", "09277", "09342"),
        # A code reused the other way round ten years later.
        move("2015-12-15", "49126", "49069"),
        move("2025-01-01", "49069", "49126"),
        # A merge followed by a second merge.
        move("2010-01-01", "25303", "25304"),
        move("2019-01-01", "25304", "25390"),
        # A retired code split between two communes: left unresolved.
        move("2000-01-01", "01999", "01001"),
        move("2000-01-01", "01999", "01002"),
        # A merged commune whose holder is split later: only the COG says which part
        # holds it, and 60694 is restored out of 60054.
        move("2019-01-01", "60455", "60054"),
        move("2019-01-01", "60694", "60054"),
        move("2024-01-01", "60054", "60054", "21"),
        move("2024-01-01", "60054", "60694", "21"),
    ]
    aliases = resolve_aliases(active, movements, {"60455": "60694", "60694": "60694"})
    assert aliases == {
        "49144": ("44180", "2018-01-01"),
        "44225": ("44180", "2018-01-01"),
        "49069": ("49126", "2025-01-01"),
        "25303": ("25390", "2019-01-01"),
        "25304": ("25390", "2019-01-01"),
        "60455": ("60694", "2024-01-01"),
    }, aliases
    # Without the COG parents, the split leaves 60455 unresolved.
    assert "60455" not in resolve_aliases(active, movements)
    assert restorations(active, movements) == {"60694": "2024-01-01"}
    sys.stdout.write("geography ok\n")


if __name__ == "__main__":
    main()
