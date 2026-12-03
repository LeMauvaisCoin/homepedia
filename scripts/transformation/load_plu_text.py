# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3", "pymupdf==2.2"]
# ///
"""LEM-22, first increment: the text of the PLU regulations, page by page, in MongoDB.

Run with `uv run --env-file .env scripts/transformation/load_plu_text.py`, with `MONGODB_URI`
set. Reads every PDF under `raw/gpu-reglements/` of the bronze and writes one
document per page to `homepedia.plu_corpus`: plan, GPU version, file, page and
its text layer (PyMuPDF, the method kept by LEM-5). Safe to run again: a page
replaces itself, and a file whose pages are all there is skipped.

A page without a text layer (a scan) is stored with an empty text and
`scanned: true`: OCR is not run here.
"""

import os
import sys
import tempfile

import pymupdf
from pymongo import ASCENDING, TEXT, MongoClient, ReplaceOne
from storage import BUCKET, r2

PREFIX = "raw/gpu-reglements/"
# Under this many characters a page is a scan, or blank: LEM-5 found no
# written page that short.
SCANNED_BELOW = 20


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
            "key": key,
            "page": number,
            "pages": len(texts),
            "text": text,
            "scanned": len(text) < SCANNED_BELOW,
        }
        for number, text in enumerate(texts, start=1)
    ]


def main() -> None:
    s3 = r2()
    listing = s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix=PREFIX)
    keys = [item["Key"] for page in listing for item in page["Contents"]]
    with MongoClient(os.environ["MONGODB_URI"]) as mongo:
        corpus = mongo["homepedia"]["plu_corpus"]
        corpus.create_index([("plan", ASCENDING), ("file", ASCENDING), ("page", ASCENDING)])
        corpus.create_index([("text", TEXT)], default_language="french")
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
        total = corpus.count_documents({})
    sys.stdout.write(
        f"{len(keys)} regulations, {written} pages written ({scanned} scanned, without text),"
        f" {unreadable} unreadable; {total} pages in homepedia.plu_corpus\n"
    )


if __name__ == "__main__":
    main()
