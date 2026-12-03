"""LEM-22: split the pages of a PLU regulation into passages by zone and theme.

Not a script: imported by `load_plu_text.py` and `evaluate_plu_passages.py`. The rules are
those of LEM-5 (`scripts/exploration/urban_planning_rules.py`), scored there on an annotated
sample: zones 34/35, themes 83 % precision and 81 % recall on the `test` split.

A passage is a run of lines of one page under the same zone and theme, given as character
offsets into the page text: the text itself stays once, in the page document.
"""

import re
import unicodedata

# Bump when the rules change: pages split by an older version are split again.
VERSION = "lem-5-rules-1"
GENERAL_ZONE = "general"
OTHER_THEME = "autre"

ZONE_CODE = r"(?:[12I]{0,2}AU|U|A|N)[A-Za-z0-9]*"
ZONE_PATTERNS = [
    re.compile(rf"^(?:ZONE|Zone)\s+({ZONE_CODE}(?: \d)?)\s*$"),  # page header ("Zone URm 1")
    re.compile(rf"^ZONE\b.*\(({ZONE_CODE})\)\s*$"),  # Paris: ZONE URBAINE GÉNÉRALE (UG)
    re.compile(rf"DISPOSITIONS APPLICABLES (?:A|À) LA ZONE ({ZONE_CODE})"),
    re.compile(rf"^ARTICLE\s+({ZONE_CODE})\s+\d+\b"),  # ARTICLE UA 10
    re.compile(rf"^Article\s+\d+\s+({ZONE_CODE})\s*:"),  # Article 10 UAA :
    re.compile(rf"^Article\s+({ZONE_CODE})\.\d+"),  # Article Ud.10
    re.compile(rf"^({ZONE_CODE})\.\d+(?:\.\d+)*\s"),  # UG.3.2 Hauteur
]
# Titles that leave the zone chapters: common rules, figures, glossary. Case-sensitive, since
# "Dispositions générales" is also a common sub-heading inside a zone article.
GENERAL = re.compile(
    r"^(?:TITRE [IVX]+\W*)?DISPOSITIONS G[ÉE]N[ÉE]RALES|^Dispositions toutes zones"
    r"|^(?:FIGURES|LEXIQUE|GLOSSAIRE)\b|PARTIE I\s*$"
)
TOC_LINES_PER_PAGE = 5
# Headings that open a new rule section: their theme replaces the current one.
MAJOR_HEADING = re.compile(
    r"^(?:ARTICLE|Article|CHAPITRE|TITRE)\b|^\d+\.\d+\s*[-\u2013]\s|^[A-Z]{1,5}\.\d+\.\d+\s|^[IVXL]+\.\s"
)
# Sub-headings change the theme only when they name one.
MINOR_HEADING = re.compile(
    r"^(?:\d+(?:\.\d+)*\s*[-\u2013.)]|[a-z]\.\s|[A-Z]{1,5}\.\d+(?:\.\d+)+\s)|:\s*$"
)
THEMES = [
    ("stationnement", r"stationnement"),
    ("emprise", r"emprise au sol|coefficient d.emprise"),
    ("hauteur", r"hauteur"),
    ("implantation", r"implantation|alignement|limites? separatives|recul|prospect"),
    ("destination", r"destination|occupations?|utilisations? du sol|interdi|mixite"),
    ("paysage", r"espaces? (?:libres?|verts?)|plantations?|paysag|pleine terre|vegetal|nature"),
    ("aspect", r"aspect|qualite urbaine|architectur|facades?|toitures?|clotures?|materiaux"),
    ("desserte", r"desserte|reseaux|acces|voirie|assainissement|eaux pluviales|dechets"),
]
THEME_NAMES = [name for name, _ in THEMES] + [OTHER_THEME]


def normalize(text: str) -> str:
    """Lowercase, unify quotes and spaces, drop bullet glyphs: what a human compares."""
    text = unicodedata.normalize("NFKC", text).lower().replace("\u2019", "'").replace("`", "'")
    text = re.sub(r"[\u2022\u25aa\u25e6\uf0a7\uf0b7\uf0d8]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def plain(text: str) -> str:
    """Lowercase without accents, for keyword matching."""
    decomposed = unicodedata.normalize("NFKD", normalize(text))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def theme_of(text: str) -> str | None:
    lowered = plain(text)
    return next((theme for theme, pattern in THEMES if re.search(pattern, lowered)), None)


def split(pages: list[str]) -> list[list[dict]]:
    """The passages of each page of one regulation, pages in order.

    The zone and theme in force carry over from one page to the next. A table of contents
    page has no passage.
    """
    zone, theme = GENERAL_ZONE, OTHER_THEME
    result: list[list[dict]] = []
    for page in pages:
        passages: list[dict] = []
        raw = page.split("\n")
        if sum("....." in line for line in raw) >= TOC_LINES_PER_PAGE:
            result.append(passages)
            continue
        offset = 0
        for index, line in enumerate(raw):
            start, end = offset, offset + len(line)
            offset = end + 1
            text = line.strip()
            if not text or "....." in text:
                continue
            if GENERAL.search(text):
                zone = GENERAL_ZONE
            for pattern in ZONE_PATTERNS:
                if match := pattern.search(text):
                    zone = match.group(1).replace(" ", "")
                    break
            # A heading's title often continues on the next line ("Article Ud.10" / "Hauteur").
            following = raw[index + 1].strip() if index + 1 < len(raw) else ""
            if len(text) <= 150 and MAJOR_HEADING.search(text):
                theme = theme_of(text) or theme_of(following) or OTHER_THEME
            elif len(text) <= 100 and MINOR_HEADING.search(text):
                theme = (
                    theme_of(text) or (theme_of(following) if len(text) <= 25 else None) or theme
                )
            if passages and (passages[-1]["zone"], passages[-1]["theme"]) == (zone, theme):
                passages[-1]["end"] = end
            else:
                passages.append({"zone": zone, "theme": theme, "start": start, "end": end})
        result.append(passages)
    return result


def passage_at(passages: list[dict], page_text: str, excerpt: str) -> dict | None:
    """The passage of a page whose text contains an excerpt, compared as a human would."""
    target = normalize(excerpt)
    return next(
        (p for p in passages if target in normalize(page_text[p["start"] : p["end"]])), None
    )
