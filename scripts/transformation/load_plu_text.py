# /// script
# requires-python = ">=3.13"
# dependencies = [
#   "boto3==1.40.70",
#   "psycopg[binary]==3.3.5",
#   "pymongo[srv]==4.15.3",
#   "pymupdf==2.2",
# ]
# ///
"""LEM-22: the text of the PLU regulations, page by page, and its passages, in MongoDB.

Run with `uv run --env-file .env scripts/transformation/load_plu_text.py`, with
`MONGODB_URI` and `DATABASE_URL` set, Tesseract installed (`brew install tesseract`) and
its French and orientation models in `.cache/tessdata` (docs/pipeline.md, "Règlements PLU").
Three steps, each safe to run again:

1. Text layer: every PDF under `raw/gpu-reglements/` of the bronze becomes one document per
   page in `homepedia.plu_corpus` (PyMuPDF, the method kept by LEM-5). A file whose pages
   are all there is skipped.
2. OCR: a page without a text layer (`scanned: true`) is read by Tesseract in French, at
   300 dpi, the orientation detected by Tesseract. A page already read is skipped.
3. Passages: each PLU regulation is split into passages by zone and theme
   (`plu_passages.py`), its zones checked against the published zoning of its plan. An
   annex (`kind: annex`: risk prevention plan, heritage area, advertising, water...) keeps
   its text and gets no passage. A file already split by the current rules is skipped.

Each page records the method that produced its text and its passages (`method`).
"""

import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import plu_passages
import psycopg
import pymupdf
from botocore.client import BaseClient
from pymongo import ASCENDING, TEXT, MongoClient, ReplaceOne, UpdateOne
from pymongo.collection import Collection
from storage import BUCKET, r2

PREFIX = "raw/gpu-reglements/"
# Under this many characters a page is a scan, or blank: LEM-5 found no
# written page that short.
SCANNED_BELOW = 20
TESSDATA = Path(__file__).resolve().parents[2] / ".cache" / "tessdata"
OCR_DPI = 300
TEXT_LAYER = f"pymupdf {pymupdf.VersionBind}"
TESSERACT = shutil.which("tesseract")


def pages_of(key: str, path: str) -> list[dict]:
    """One document per page of a regulation; `key` is `<prefix><plan>/<version>/<file>`."""
    plan, version, file = key.removeprefix(PREFIX).split("/", 2)
    with pymupdf.open(path) as document:
        texts = [page.get_text().strip() for page in document]
    return [
        {
            "_id": f"{plan}/{version}/{file}#{number}",
            "plan": plan,
            "version": version,
            "file": file,
            "kind": plu_passages.document_kind(file),
            "key": key,
            "page": number,
            "pages": len(texts),
            "text": text,
            "scanned": len(text) < SCANNED_BELOW,
            "method": {"text": TEXT_LAYER},
        }
        for number, text in enumerate(texts, start=1)
    ]


def load_text_layer(corpus: Collection, s3: BaseClient, keys: list[str]) -> None:
    # Pages loaded before the method was recorded came from the same text layer.
    corpus.update_many({"method": None}, {"$set": {"method": {"text": TEXT_LAYER}}})
    written = scanned = unreadable = 0
    for key in keys:
        stored = corpus.find_one({"key": key}, {"pages": 1})
        if stored and corpus.count_documents({"key": key}) == stored["pages"]:
            continue
        with tempfile.NamedTemporaryFile(suffix=".pdf") as file:
            s3.download_fileobj(BUCKET, key, file)
            file.flush()
            try:
                pages = pages_of(key, file.name)
            except pymupdf.FileDataError:
                unreadable += 1
                sys.stdout.write(f"unreadable, left out: {key}\n")
                continue
        if pages:
            corpus.bulk_write([ReplaceOne({"_id": p["_id"]}, p, upsert=True) for p in pages])
        written += len(pages)
        scanned += sum(p["scanned"] for p in pages)
    sys.stdout.write(
        f"text layer: {len(keys)} regulations, {written} pages written ({scanned} scanned),"
        f" {unreadable} unreadable\n"
    )


def tesseract_version() -> str:
    """The Tesseract release, after checking that it and its models are installed."""
    models = [TESSDATA / f"{model}.traineddata" for model in ("fra", "osd")]
    if TESSERACT is None or not all(model.exists() for model in models):
        sys.exit("Tesseract or its models are missing: see docs/pipeline.md, Règlements PLU")
    output = subprocess.run([TESSERACT, "--version"], capture_output=True, text=True, check=True)
    return output.stdout.split("\n", 1)[0]


def ocr(path: str, number: int) -> str:
    """French text of one page (1-based). `--psm 1` lets Tesseract detect and undo a rotation."""
    with pymupdf.open(path) as document:
        png = document[number - 1].get_pixmap(dpi=OCR_DPI).tobytes("png")
    result = subprocess.run(
        [TESSERACT, "-", "-", "-l", "fra", "--psm", "1", "--tessdata-dir", str(TESSDATA)],
        input=png,
        capture_output=True,
        check=True,
        # One thread per process: the pages are spread over the processes instead.
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    return result.stdout.decode().strip()


def load_ocr(corpus: Collection, s3: BaseClient) -> None:
    method = f"{tesseract_version()}, fra tessdata_best, {OCR_DPI} dpi, psm 1"
    todo: dict[str, list[int]] = defaultdict(list)
    for page in corpus.find({"scanned": True, "method.ocr": None}, {"key": 1, "page": 1}):
        todo[page["key"]].append(page["page"])
    done = 0
    with ProcessPoolExecutor() as pool:
        for key, numbers in sorted(todo.items()):
            with tempfile.NamedTemporaryFile(suffix=".pdf") as file:
                s3.download_fileobj(BUCKET, key, file)
                file.flush()
                texts = pool.map(ocr, [file.name] * len(numbers), numbers)
                updates = [
                    UpdateOne(
                        {"key": key, "page": number},
                        {"$set": {"text": text, "method.ocr": method}},
                    )
                    for number, text in zip(numbers, texts, strict=True)
                ]
            corpus.bulk_write(updates)
            # The new text changes the passages of the whole file: split it again.
            corpus.update_many({"key": key}, {"$unset": {"method.passages": ""}})
            done += len(numbers)
            sys.stdout.write(f"ocr: {done} pages, {key}\n")
    sys.stdout.write(f"ocr: {done} scanned pages read\n")


def zoning_labels() -> dict[str, set[str]]:
    """The zone labels of the published zoning, by Géoportail partition."""
    labels: dict[str, set[str]] = defaultdict(set)
    with psycopg.connect(os.environ["DATABASE_URL"]) as database:
        rows = database.execute(
            "select distinct z.plan, z.label from public.urban_zones z"
            " join public.publications p on p.id = z.publication_id"
            " where p.scope = 'zoning' and p.status = 'published'"
        )
        for plan, label in rows:
            labels[plu_passages.document_plan(plan)].add(label)
    return labels


def load_passages(corpus: Collection) -> None:
    # Pages loaded before the kind was recorded.
    for file in corpus.distinct("file", {"kind": None}):
        corpus.update_many({"file": file}, {"$set": {"kind": plu_passages.document_kind(file)}})
    labels = zoning_labels()
    files = corpus.distinct("key", {"method.passages": {"$ne": plu_passages.VERSION}})
    unzoned = 0
    for key in files:
        pages = list(
            corpus.find({"key": key}, {"text": 1, "plan": 1, "kind": 1}).sort("page", ASCENDING)
        )
        if pages[0]["kind"] == plu_passages.PLU:
            split = plu_passages.split(
                [page["text"] for page in pages], labels.get(pages[0]["plan"])
            )
            unzoned += pages[0]["plan"] not in labels
        else:
            split = [[] for _ in pages]
        corpus.bulk_write(
            [
                UpdateOne(
                    {"_id": page["_id"]},
                    {"$set": {"passages": passages, "method.passages": plu_passages.VERSION}},
                )
                for page, passages in zip(pages, split, strict=True)
            ]
        )
    sys.stdout.write(
        f"passages: {len(files)} files split ({plu_passages.VERSION}),"
        f" {unzoned} regulations without a published zoning\n"
    )


def main() -> None:
    s3 = r2()
    listing = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX)
    keys = [item["Key"] for page in listing for item in page["Contents"]]
    with MongoClient(os.environ["MONGODB_URI"]) as mongo:
        corpus = mongo["homepedia"]["plu_corpus"]
        corpus.create_index([("plan", ASCENDING), ("file", ASCENDING), ("page", ASCENDING)])
        corpus.create_index([("text", TEXT)], default_language="french")
        corpus.create_index(
            [("plan", ASCENDING), ("passages.zone", ASCENDING), ("passages.theme", ASCENDING)]
        )
        # Every step reads and writes a regulation by its key.
        corpus.create_index([("key", ASCENDING), ("page", ASCENDING)])
        load_text_layer(corpus, s3, keys)
        load_ocr(corpus, s3)
        load_passages(corpus)
        sys.stdout.write(f"{corpus.count_documents({})} pages in homepedia.plu_corpus\n")


if __name__ == "__main__":
    main()
