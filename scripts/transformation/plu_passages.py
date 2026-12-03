"""LEM-22: split the pages of a PLU regulation into passages by zone and theme.

Not a script: imported by `load_plu_text.py` and `evaluate_plu_passages.py`. The rules are
those of LEM-5 (`scripts/exploration/urban_planning_rules.py`), scored there on an annotated
sample: zones 34/35, themes 83 % precision and 81 % recall on the `test` split. LEM-22 added
the zoning: a zone is one the zoning of the plan knows, named by its label.

A passage is a run of lines of one page under the same zone and theme, given as character
offsets into the page text: the text itself stays once, in the page document.
"""

import re
import unicodedata
from collections.abc import Iterable

# Bump when the rules change: pages split by an older version are split again.
VERSION = "lem-22-rules-2"
GENERAL_ZONE = "general"
OTHER_THEME = "autre"

PLU = "plu"
ANNEX = "annex"
# The CNIG name of the written regulation: `<code>_reglement[_<part>]_<date>[_<sector>].pdf`.
# Any other file with "reglement" in its name is an annex: risk prevention plan, heritage
# area, advertising, water, waste or road regulation.
PLU_FILE = re.compile(
    r"(?i)^[0-9AB]+_reglement(?:_(?:sect)?\d{1,2}|_[a-z]\d?)?_\d{8}(?:_[a-z0-9]{1,3})?\.pdf$"
)


def document_kind(file: str) -> str:
    return PLU if PLU_FILE.match(file) else ANNEX


def document_plan(zoning_plan: str) -> str:
    """The Géoportail partition of a zoning plan, as the regulations are stored under.

    The zoning names a plan `<siren>_<type>_<date>[_<sector>]`, or by its partition
    `DU_<code>[_<sector>]`. Same rule as `repositories/urban_planning.py` of the API.
    """
    parts = zoning_plan.split("_")
    if parts[0] == "DU":
        return zoning_plan
    return "_".join(["DU", parts[0], *parts[3:4]])


# A zone code as written when the zoning of the plan is unknown.
ZONE_CODE = re.compile(r"(?:[12I]{0,2}AU|U|A|N)[A-Za-z0-9]*")
# Where a line may name its zone; the candidate is kept only if `resolve` knows it.
CANDIDATE = r"[0-9A-Za-z][0-9A-Za-z-]*"
ZONE_MARKERS = [
    # A heading that ends on one code: "Zone URm 1", "ZONE URBAINE GÉNÉRALE (UG)",
    # "DISPOSITIONS APPLICABLES A LA ZONE UA", "Règlement zone 1AU / secteurs 1AUi, 1AUv".
    # A list of sectors ("zone UB1, UB2") keeps the zone in force.
    re.compile(
        rf"(?i)\bzones?\b[^.;:,]*?[\s(\u2013-]({CANDIDATE}(?: \d)?)\)?(?:\s*/\s*secteurs?\b.*)?\s*$"
    ),
    # ARTICLE UA 10, Article Ud.10
    re.compile(rf"(?i)^article\s+({CANDIDATE})\s*[-\u2013.]?\s*[IVX\d]+\b"),
    re.compile(
        rf"(?i)^article\s+\d+\s*[-\u2013]?\s*({CANDIDATE})\s*[-\u2013:]"
    ),  # Article 10 UAA :
    re.compile(rf"^({CANDIDATE})[.-]\d+(?:[.\d]*)(?:\s|$)"),  # UG.3.2 Hauteur, UCV-3
]
MAX_ZONE_HEADING = 120
# What stands before "zone" in a heading: nothing ("Zone UA", "2. Zone UA"), a separator
# ("Page 3 sur 80 - ZONE UA"), capitals, or a heading word. "Dans la zone UA" is a sentence.
NUMBERING = re.compile(r"^[\W\d]+")
HEADING_LEAD = re.compile(
    r"(?i)[-\u2013|:/]\s*$|\b(?:r[èe]glements?|dispositions|r[èe]gles|chapitre|titre|section|partie)\b"
)
# Lines at the top and at the bottom of a page where a running header or footer sits.
EDGE_LINES = 2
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


def squeeze(code: str) -> str:
    """A code without its punctuation: the zoning writes `IAUX.zaa`, the text `IAUXZAA`."""
    return re.sub(r"[^0-9A-Za-z]", "", code)


def families(label: str) -> list[str]:
    """A label and the zones it is a sector of: `UAe1`, `UAe`, `UA`, `U`."""
    codes = [label]
    for suffix in (r"[\d\W]+$", r"[a-z]+$", r"[\d\W]+$"):
        if (shorter := re.sub(suffix, "", codes[-1])) and shorter != codes[-1]:
            codes.append(shorter)
    return [*codes, label[0]] if label[0] in "UAN" else codes


def zone_codes(labels: Iterable[str]) -> dict[str, str]:
    """The codes a regulation of a plan may name, from the zone labels of its zoning.

    A regulation often writes the zone (`UA`) where the zoning labels its sectors (`UA1`,
    `UAe2`). Keys are the code without punctuation, and its lowercase form when it is long
    enough not to be a French word (`au`, `a`, `ne`).
    """
    codes: dict[str, str] = {}
    for label in sorted(labels):
        for code in families(label):
            key = squeeze(code)
            codes.setdefault(key, code)
            if len(key) > 2:
                codes.setdefault(key.lower(), code)
    return codes


def resolve(token: str, codes: dict[str, str] | None) -> str | None:
    """The zone a candidate names, or None: `U9` is article 9 of `U`, `UG-AUG1` starts by `UG`."""
    token = token.replace(" ", "")
    for candidate in (token, token.rstrip("0123456789"), re.split(r"[-.]", token)[0]):
        if codes is None:
            if ZONE_CODE.fullmatch(candidate):
                return candidate
            continue
        key = squeeze(candidate)
        if zone := codes.get(key) or codes.get(key.lower()):
            return zone
    return None


def heading_lead(lead: str) -> bool:
    lead = NUMBERING.sub("", lead)
    if lead.lower().startswith("voir"):
        return False
    return not lead or lead.upper() == lead or bool(HEADING_LEAD.search(lead))


def zone_named(text: str, codes: dict[str, str] | None) -> str | None:
    """The zone a heading opens. A sentence that merely cites a zone is not a heading."""
    text = text.rstrip(" .")
    if not text or len(text) > MAX_ZONE_HEADING or text[0].islower() or text[-1] in ";,":
        return None
    for marker in ZONE_MARKERS:
        if (match := marker.search(text)) and (zone := resolve(match.group(1), codes)):
            if marker is ZONE_MARKERS[0] and not heading_lead(text[: match.start()]):
                continue
            return zone
    return None


def running_zone(lines: list[str], codes: dict[str, str] | None) -> str | None:
    """The zone a page gives alone in its running header or footer, when the zoning knows it."""
    if codes is None:
        return None
    written = [line.strip() for line in lines if line.strip()]
    for text in written[:EDGE_LINES] + written[-EDGE_LINES:]:
        if re.fullmatch(CANDIDATE, text) and (zone := resolve(text, codes)):
            return zone
    return None


def split(pages: list[str], labels: Iterable[str] | None = None) -> list[list[dict]]:
    """The passages of each page of one regulation, pages in order.

    `labels` are the zone labels of the zoning of the plan: a zone is then named by its
    label, and a code the zoning does not know is not a zone. Without them, any code
    shaped like one is kept. The zone and theme in force carry over from one page to the
    next. A table of contents page has no passage.
    """
    codes = None if labels is None else zone_codes(labels)
    zone, theme = GENERAL_ZONE, OTHER_THEME
    result: list[list[dict]] = []
    for page in pages:
        passages: list[dict] = []
        raw = page.split("\n")
        if sum("....." in line for line in raw) >= TOC_LINES_PER_PAGE:
            result.append(passages)
            continue
        zone = running_zone(raw, codes) or zone
        offset = 0
        for index, line in enumerate(raw):
            start, end = offset, offset + len(line)
            offset = end + 1
            text = line.strip()
            if not text or "....." in text:
                continue
            if GENERAL.search(text):
                zone = GENERAL_ZONE
            zone = zone_named(text, codes) or zone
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
