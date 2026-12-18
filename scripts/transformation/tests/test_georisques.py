# /// script
# requires-python = ">=3.13"
# dependencies = ["duckdb==1.4.2"]
# ///
"""Self-check of `sources/georisques.py` (`clay_risk` and `seismic_tri`) on small examples.

Run with `uv run scripts/transformation/tests/test_georisques.py`.
"""

import sys

from helpers import PARIS_CODES, connect, exclusions


def check_clay_risk() -> None:
    database = connect(
        "clay_risk",
        {
            "rows": (
                "code_insee nb_batiments part_batiments_exposition_forte_pct"
                " part_batiments_exposition_moyenne_pct part_batiments_exposition_faible_pct"
                " part_batiments_exposition_nulle_pct classe_exposition_commune",
                [
                    ("01001", "596", "0.0", "100.0", "0.0", "0.0", "moyen"),
                    ("01002", "337", "8.3", "85.2", "3.3", "3.2", "moyen"),
                    # Former code excluded rather than averaged blindly.
                    ("49069", "100", "50.0", "50.0", "0.0", "0.0", "fort"),
                    # Out of COG excluded.
                    ("97501", "200", "0.0", "0.0", "0.0", "100.0", "nulle"),
                    # Missing commune code excluded.
                    (None, "50", "0.0", "0.0", "0.0", "100.0", "nulle"),
                ],
            )
        },
        PARIS_CODES,
    )
    reasons = exclusions(database)
    gold = {row[1]: row[3:] for row in database.table("gold").fetchall()}
    assert gold == {
        "01001": (596, 0.0, 100.0, 0.0, 0.0, "moyen"),
        "01002": (337, 8.3, 85.2, 3.3, 3.2, "moyen"),
    }, gold
    assert reasons == {"kept": 2, "former_code": 1, "out_of_cog": 1, "missing_commune": 1}, reasons


def check_seismic_tri() -> None:
    database = connect(
        "seismic_tri",
        {
            "seismic": (
                "code_insee code_zone zone_sismicite",
                [
                    ("01001", "2", "2 - FAIBLE"),
                    # Lower zone with larger label must not override zone 2's label.
                    ("01001", "1", "TRES FAIBLE"),
                    # Incomplete or out-of-range seismic rows excluded so zone and label stay valid.
                    ("01002", "", "2 - FAIBLE"),
                    ("01002", "0", "0 - INVALIDE"),
                    ("01002", "3", None),
                    # Paris is indexed by arrondissement (75101..75120) in zonage_sismique.
                    ("75101", "1", "1 - TRES FAIBLE"),
                    ("97501", "1", "1 - TRES FAIBLE"),
                    (None, "2", "2 - FAIBLE"),
                ],
            ),
            "tri": (
                "code_insee code_national_tri",
                [
                    ("75056", "01IDF20160001"),
                    ("75056", "01IDF20160001"),
                    # Second distinct TRI covering the same commune.
                    ("75056", "01IDF20160002"),
                    # Former code resolves to current commune 49126.
                    ("49069", "01PDL20160002"),
                    # TRI rows without a code must be excluded and keep in_flood_tri False.
                    ("01002", None),
                    ("01002", ""),
                    (None, "01IDF20160099"),
                ],
            ),
        },
        PARIS_CODES,
    )
    reasons = exclusions(database)
    gold = {row[1]: row[3:] for row in database.table("gold").fetchall()}
    assert gold == {
        "01001": (2, "2 - FAIBLE", False, 0),
        "01002": (None, None, False, 0),
        "49126": (None, None, True, 1),
        "75056": (1, "1 - TRES FAIBLE", True, 2),
    }, gold
    assert reasons == {
        "kept": 7,
        "out_of_cog": 1,
        "invalid_seismic": 3,
        "missing_tri_code": 2,
        "missing_commune": 2,
    }, reasons


def main() -> None:
    check_clay_risk()
    check_seismic_tri()
    sys.stdout.write("georisques ok\n")


if __name__ == "__main__":
    main()
