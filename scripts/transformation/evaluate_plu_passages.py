# /// script
# requires-python = ">=3.13"
# dependencies = ["pymongo[srv]==4.15.3"]
# ///
"""LEM-22: score the published PLU passages and OCR against annotated samples.

Run with `uv run --env-file .env scripts/transformation/evaluate_plu_passages.py`, with
`MONGODB_URI` set, after `load_plu_text.py`. Reads what MongoDB holds, not a fresh split:
the score is the one of the published output.

- Passages: the LEM-5 sample (`scripts/exploration/urban_planning_annotations.csv`, rows
  `passage`), one line drawn at random with its expected zone and theme. The sample covers
  six regulations, so a zone found in a sector of the expected zone (`UB6` for `UB`) counts.
- Zones over the corpus: the share of PLU regulations where no zone was found. The sample
  cannot see a regulation whose layout the rules do not read.
- OCR: `plu_ocr_annotations.csv`, one line per scanned page, transcribed from the image.

Prints Markdown tables and exits with 1 when the `test` split falls under a publication
threshold (docs/pipeline.md, "Règlements PLU").
"""

import csv
import os
import re
import sys
from collections import Counter
from pathlib import Path

from plu_passages import GENERAL_ZONE, PLU, THEME_NAMES, normalize, passage_at, squeeze
from pymongo import MongoClient
from pymongo.collection import Collection

ROOT = Path(__file__).resolve().parents[2]
PASSAGES = ROOT / "scripts" / "exploration" / "urban_planning_annotations.csv"
OCR = Path(__file__).with_name("plu_ocr_annotations.csv")
# Publication thresholds on the `test` split, a few points under the LEM-5 scores.
MIN_ZONE_ACCURACY = 0.90
MIN_THEME_PRECISION = 0.75
MIN_THEME_RECALL = 0.75
MIN_OCR_WORD_RECALL = 0.80
# A regulation of a few pages is a cover or a notice: it has no zone chapter to find.
MIN_PAGES = 20
MAX_UNZONED_REGULATIONS = 0.10


def table(title: str, columns: list[str], rows: list[list[object]]) -> None:
    lines = [f"\n### {title}\n", "| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines += ["| " + " | ".join(str(v) for v in row) + " |" for row in rows]
    sys.stdout.write("\n".join(lines) + "\n")


def ratio(part: float, whole: float) -> float:
    return part / whole if whole else 0.0


def words(text: str) -> list[str]:
    return re.findall(r"\w+", normalize(text))


def word_recall(reference: str, candidate: str) -> float:
    """Share of reference words found in the candidate, ignoring order."""
    found = Counter(words(candidate))
    expected = words(reference)
    hits = 0
    for word in expected:
        if found[word]:
            found[word] -= 1
            hits += 1
    return ratio(hits, len(expected))


def score_passages(corpus: Collection, split: str) -> dict[str, float]:
    with PASSAGES.open() as file:
        rows = [r for r in csv.DictReader(file) if (r["kind"], r["split"]) == ("passage", split)]
    pairs, errors, zones = [], [], 0
    for ref in rows:
        page = corpus.find_one(
            {"file": ref["file"], "page": int(ref["page"])}, {"text": 1, "passages": 1}
        )
        if page is None or "passages" not in page:
            sys.exit(f"{ref['file']} page {ref['page']} is not split: run load_plu_text.py")
        found = passage_at(page["passages"], page["text"], ref["passage"])
        zone, theme = (found["zone"], found["theme"]) if found else ("not found", "not found")
        same_zone = squeeze(zone).lower().startswith(squeeze(ref["zone"]).lower())
        zones += same_zone
        pairs.append((ref["label"], theme))
        if not same_zone or theme != ref["label"]:
            errors.append(
                [
                    ref["file"],
                    ref["page"],
                    ref["passage"][:50],
                    f"{ref['zone']} / {ref['label']}",
                    f"{zone} / {theme}",
                ]
            )
    rows_out, precisions, recalls = [], [], []
    for theme in [t for t in THEME_NAMES if any(gold == t for gold, _ in pairs)]:
        hits = sum(gold == found == theme for gold, found in pairs)
        predicted = sum(found == theme for _, found in pairs)
        expected = sum(gold == theme for gold, _ in pairs)
        precisions.append(ratio(hits, predicted))
        recalls.append(ratio(hits, expected))
        rows_out.append(
            [theme, expected, predicted, hits, f"{precisions[-1]:.0%}", f"{recalls[-1]:.0%}"]
        )
    result = {
        "zone accuracy": ratio(zones, len(rows)),
        "theme precision": sum(precisions) / len(precisions),
        "theme recall": sum(recalls) / len(recalls),
    }
    table(
        f"Themes, {split} split ({len(rows)} lines, zones {zones}/{len(rows)})",
        ["theme", "expected", "predicted", "correct", "precision", "recall"],
        rows_out,
    )
    table(f"Errors, {split} split", ["file", "page", "line", "expected", "found"], errors)
    return result


def score_zones(corpus: Collection) -> float:
    """Share of the PLU regulations of `MIN_PAGES` pages or more where no zone was found."""
    files = list(
        corpus.aggregate(
            [
                {"$match": {"kind": PLU}},
                {"$unwind": "$passages"},
                {
                    "$group": {
                        "_id": "$key",
                        "pages": {"$max": "$pages"},
                        "passages": {"$sum": 1},
                        "zoned": {
                            "$sum": {"$cond": [{"$ne": ["$passages.zone", GENERAL_ZONE]}, 1, 0]}
                        },
                    }
                },
                {"$match": {"pages": {"$gte": MIN_PAGES}}},
                {"$sort": {"_id": 1}},
            ]
        )
    )
    unzoned = [file for file in files if not file["zoned"]]
    passages = sum(file["passages"] for file in files)
    table(
        f"Zones over the corpus ({len(files)} PLU regulations of {MIN_PAGES} pages or more)",
        ["measure", "value"],
        [
            [
                "regulations without a zone",
                f"{len(unzoned)} ({ratio(len(unzoned), len(files)):.0%})",
            ],
            [
                "passages outside a zone",
                f"{ratio(passages - sum(file['zoned'] for file in files), passages):.0%}",
            ],
            *[["without a zone", file["_id"].rsplit("/", 1)[-1]] for file in unzoned],
        ],
    )
    return ratio(len(unzoned), len(files))


def score_ocr(corpus: Collection) -> float:
    with OCR.open() as file:
        rows = list(csv.DictReader(file))
    out, recalls = [], []
    for ref in rows:
        page = corpus.find_one({"key": ref["key"], "page": int(ref["page"])}, {"text": 1})
        if page is None:
            sys.exit(f"{ref['key']} page {ref['page']} is not in plu_corpus")
        recall = word_recall(ref["passage"], page["text"])
        recalls.append(recall)
        out.append([ref["key"].rsplit("/", 1)[-1], ref["page"], ref["note"], f"{recall:.0%}"])
    table("OCR of scanned pages", ["file", "page", "page kind", "word recall"], out)
    return sum(recalls) / len(recalls)


def main() -> None:
    with MongoClient(os.environ["MONGODB_URI"]) as mongo:
        corpus = mongo["homepedia"]["plu_corpus"]
        scores = {split: score_passages(corpus, split) for split in ("dev", "test")}
        unzoned = score_zones(corpus)
        ocr = score_ocr(corpus)
    table(
        "Summary",
        ["measure", "dev", "test", "threshold (test)"],
        [
            [name, f"{scores['dev'][name]:.0%}", f"{scores['test'][name]:.0%}", f"{floor:.0%}"]
            for name, floor in [
                ("zone accuracy", MIN_ZONE_ACCURACY),
                ("theme precision", MIN_THEME_PRECISION),
                ("theme recall", MIN_THEME_RECALL),
            ]
        ]
        + [
            ["regulations without a zone", "", f"{unzoned:.0%}", f"{MAX_UNZONED_REGULATIONS:.0%}"],
            ["OCR word recall (mean)", "", f"{ocr:.0%}", f"{MIN_OCR_WORD_RECALL:.0%}"],
        ],
    )
    failed = [
        name
        for name, value, floor in [
            ("zone accuracy", scores["test"]["zone accuracy"], MIN_ZONE_ACCURACY),
            ("theme precision", scores["test"]["theme precision"], MIN_THEME_PRECISION),
            ("theme recall", scores["test"]["theme recall"], MIN_THEME_RECALL),
            ("OCR word recall", ocr, MIN_OCR_WORD_RECALL),
        ]
        if value < floor
    ]
    if unzoned > MAX_UNZONED_REGULATIONS:
        failed.append("regulations without a zone")
    if failed:
        sys.exit(f"under the publication threshold: {', '.join(failed)}")


if __name__ == "__main__":
    main()
