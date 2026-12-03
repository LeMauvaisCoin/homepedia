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
from plu_passages import document_kind, document_plan, passage_at, split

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


# The zoning of the plan: sectors of UA, a zone AU, and a code the text writes without its dot.
LABELS = ["UA1", "UA2", "1AU", "N", "IAUX.zaa"]
ZONED = [
    "TITRE I DISPOSITIONS GÉNÉRALES\nLa zone UA couvre le centre.\nEn limite de zone N.",
    "Règlement zone UA\nARTICLE 2 : STATIONNEMENT\nDeux places.\nvoir aussi la zone N",
    "Dispositions applicables en secteur de zone UA1, UA2\nARTICLE UZ 3\nArticle 10 - 1AU -",
    "Article 4 IAUXZAA : Desserte\nARTICLE U9 - Hauteur\nREGLES EN ZONE A URBANISER 1AU.",
    "Texte.\nN",
]


def check_zoning() -> None:
    # The zones of each page, in order, whatever the themes.
    general, header, sectors, punctuated, footer = (
        list(dict.fromkeys(p["zone"] for p in page)) for page in split(ZONED, LABELS)
    )
    # A sentence citing a zone opens none.
    assert general == ["general"]
    assert header == ["UA"]
    # A list of sectors and a code the zoning does not know (UZ) keep the zone in force.
    assert sectors == ["UA", "1AU"]
    # The zone takes the label of the zoning; `U9` is article 9 of the U zones.
    assert punctuated == ["IAUX.zaa", "U", "1AU"]
    # A code alone at the edge of a page is its running header.
    assert footer == ["N"]
    # Without the zoning, any code shaped like one is a zone.
    assert split(["ARTICLE UZ 3\nTexte."])[0][0]["zone"] == "UZ"


def check_documents() -> None:
    for file in (
        "01053_reglement_20250623.pdf",
        "200054807_reglement_20260803_A.pdf",
        "200069110_reglement_SECT01_20260309.pdf",
    ):
        assert document_kind(file) == "plu", file
    for file in (
        "97209_reglement_pprn_20250930.pdf",
        "80021_PPRT_reglement_20251211.pdf",
        "85191_reglement_local_publicite_20260713.pdf",
    ):
        assert document_kind(file) == "annex", file
    assert document_plan("DU_01053") == "DU_01053"
    assert document_plan("200033579_PLUI_20241212_A") == "DU_200033579_A"


if __name__ == "__main__":
    check()
    check_zoning()
    check_documents()
    sys.stdout.write("plu_passages: ok\n")
