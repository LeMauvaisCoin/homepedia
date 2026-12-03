# /// script
# requires-python = ">=3.13"
# dependencies = []
# ///
"""Self-check of `plu_passages.py` on a small regulation with known passages.

Run with `uv run scripts/transformation/tests/test_plu_passages.py`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from plu_passages import passage_at, split

PAGES = [
    # A table of contents: no passage.
    "SOMMAIRE\n" + "\n".join(f"Article UA {n} ........ {n}" for n in range(1, 7)),
    "TITRE I DISPOSITIONS GÉNÉRALES\nLe présent règlement s'applique à toute la commune.",
    "DISPOSITIONS APPLICABLES A LA ZONE UA\n"
    "ARTICLE UA 10 Hauteur maximale des constructions\n"
    "La hauteur est limitée à 9 mètres.\n"
    "\n"
    "ARTICLE UA 12 Stationnement\n"
    "Deux places par logement.",
    # The theme carries over a page break; a heading on two lines.
    "Les places visiteurs sont en surface.\nArticle Ud.10\nHauteur\nR+2 au plus.",
]


def check() -> None:
    toc, general, zone_ua, zone_ud = split(PAGES)
    assert toc == []
    assert [(p["zone"], p["theme"]) for p in general] == [("general", "autre")]
    assert [(p["zone"], p["theme"]) for p in zone_ua] == [
        ("UA", "autre"),
        ("UA", "hauteur"),
        ("UA", "stationnement"),
    ]
    assert [(p["zone"], p["theme"]) for p in zone_ud] == [
        ("UA", "stationnement"),
        ("Ud", "hauteur"),
    ]
    # Offsets cut the page text, from the first line of the passage to the end of its last.
    height = zone_ua[1]
    assert PAGES[2][height["start"] : height["end"]] == (
        "ARTICLE UA 10 Hauteur maximale des constructions\nLa hauteur est limitée à 9 mètres."
    )
    found = passage_at(zone_ua, PAGES[2], "deux  places PAR logement")
    assert found is not None and found["theme"] == "stationnement"
    assert passage_at(zone_ua, PAGES[2], "absent du texte") is None


if __name__ == "__main__":
    check()
    sys.stdout.write("plu_passages: ok\n")
