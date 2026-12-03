# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3"]
# ///
"""LEM-20: copy the raw source files listed in `sources.json` to the R2 bronze layer.

Run with `uv run --env-file .env scripts/ingestion/collect_files.py [source ...]`. Needs
`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` (the `homepedia-collecteur` token) and
`MONGODB_URI`. Each file is
streamed from its publisher to `raw/<dataset>/<version>/<filename>` without
touching the local disk. A file already in R2 with the same size is skipped, so
a rerun only fetches what is new or failed. Every run writes a manifest to
`raw/_manifests/<timestamp>.json` with the URL, key, size, SHA-256 and status of
each file, then copies it to the MongoDB `homepedia.manifests` collection.
"""

import hashlib
import http.client
import json
import os
import sys
import threading
import time
import urllib.parse
import zlib
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Protocol, TypedDict

import boto3
from boto3.s3.transfer import TransferConfig
from botocore.client import BaseClient
from botocore.exceptions import ClientError
from pymongo import ASCENDING, DESCENDING, MongoClient, ReplaceOne
from pymongo.errors import PyMongoError

ENDPOINT = "https://8613fa38c801e87e757f60d380673316.r2.cloudflarestorage.com"
BUCKET = "homepedia-data"
SOURCES = Path(__file__).with_name("sources.json")
# `identity`: some publishers gzip on the fly, which would store gzip bytes under a `.csv` key.
HEADERS = {"User-Agent": "homepedia-collector/1.0", "Accept-Encoding": "identity"}
ATTEMPTS = 3
RESUMES = 50
# Seconds without a byte before a download counts as stalled and is resumed.
STALL = 30
# Bytes asked from a source at a time: what a stall can lose and a resume fetches again.
PIECE = 1 << 20
TRANSFER = TransferConfig(multipart_chunksize=64 * 1024 * 1024, max_concurrency=4)
# INSEE stalls every Melodi download as soon as two run at once: one at a time.
MELODI = "https://api.insee.fr/melodi/"
MELODI_LOCK = threading.Lock()


class Source(TypedDict, total=False):
    source: str
    dataset: str
    title: str
    url: str
    filename: str
    version: str
    gzip: bool


class Entry(TypedDict, total=False):
    source: str
    title: str
    source_url: str
    key: str
    size: int
    sha256: str
    last_modified: str
    status: str
    error: str
    gzip: bool


class HTTPError(OSError):
    """An HTTP error status, kept so callers can tell client errors from server errors."""

    def __init__(self, status: int, url: str) -> None:
        super().__init__(f"HTTP {status} for {url}")
        self.status = status


class Readable(Protocol):
    def read(self, amount: int = -1, /) -> bytes: ...


class HashingReader:
    """File-like wrapper that counts and hashes the source bytes it reads."""

    def __init__(self, raw: Readable) -> None:
        self.raw = raw
        self.digest = hashlib.sha256()
        self.size = 0

    def read(self, amount: int = -1) -> bytes:
        chunk = self.raw.read(amount)
        self.digest.update(chunk)
        self.size += len(chunk)
        return chunk


def take(buffer: bytearray, amount: int) -> bytes:
    """Remove and return the first `amount` bytes of `buffer`, or all of it when negative."""
    size = len(buffer) if amount < 0 else amount
    out = bytes(buffer[:size])
    del buffer[:size]
    return out


class IterReader:
    """File-like view of an iterator of byte chunks, for paged API sources."""

    def __init__(self, chunks: Iterator[bytes]) -> None:
        self.chunks = chunks
        self.buffer = bytearray()

    def read(self, amount: int = -1) -> bytes:
        while amount < 0 or len(self.buffer) < amount:
            chunk = next(self.chunks, None)
            if chunk is None:
                break
            self.buffer += chunk
        return take(self.buffer, amount)


class GzipReader:
    """File-like wrapper that gzips another reader on the fly."""

    def __init__(self, raw: Readable) -> None:
        self.raw = raw
        self.compressor = zlib.compressobj(6, zlib.DEFLATED, 31)
        self.buffer = bytearray()
        self.done = False

    def read(self, amount: int = -1) -> bytes:
        while not self.done and (amount < 0 or len(self.buffer) < amount):
            chunk = self.raw.read(1 << 20)
            if chunk:
                self.buffer += self.compressor.compress(chunk)
            else:
                self.buffer += self.compressor.flush()
                self.done = True
        return take(self.buffer, amount)


class ResumingReader:
    """Body of a URL that resumes with a Range request when the server stalls or cuts it.

    INSEE Melodi stalls its large files after about 20 MB; a resume goes on from there.
    """

    def __init__(self, url: str) -> None:
        self.url = url
        self.offset = 0
        self.resumes = 0
        self.response: http.client.HTTPResponse | None = open_url(url, timeout=STALL)

    def read(self, amount: int = -1) -> bytes:
        """Read `amount` bytes, fewer only at the end: the S3 transfer relies on full reads."""
        # Small pieces: a stall in one large read would lose its bytes and resume from its start.
        buffer = bytearray()
        while amount < 0 or len(buffer) < amount:
            piece = self.piece(PIECE if amount < 0 else min(PIECE, amount - len(buffer)))
            if not piece:
                break
            buffer += piece
        return bytes(buffer)

    def piece(self, amount: int) -> bytes:
        while True:
            try:
                # Reopening inside the try: a failed reconnection is one more resume, not the end.
                if self.response is None:
                    self.response = open_url(self.url, offset=self.offset, timeout=STALL)
                chunk = self.response.read(amount)
            except (OSError, http.client.HTTPException) as error:
                refused = isinstance(error, HTTPError) and error.status < 500
                if self.resumes == RESUMES or (refused and error.status != 429):
                    raise
                self.resumes += 1
                # A stall is resumed at once; a refused reconnection gets a pause first.
                if self.response is None:
                    time.sleep(min(5 * self.resumes, 30))
                self.close()
                continue
            self.offset += len(chunk)
            return chunk

    def close(self) -> None:
        if self.response is not None:
            self.response.close()
            self.response = None


def open_url(
    url: str, method: str = "GET", offset: int = 0, timeout: int = 120
) -> http.client.HTTPResponse:
    """Open an HTTPS request from byte `offset`, following redirects. Raises OSError on errors."""
    headers = HEADERS | ({"Range": f"bytes={offset}-"} if offset else {})
    for _ in range(5):
        parts = urllib.parse.urlsplit(url)
        connection = http.client.HTTPSConnection(parts.netloc, timeout=timeout)
        target = f"{parts.path}?{parts.query}" if parts.query else parts.path
        connection.request(method, target, headers=headers)
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308):
            url = urllib.parse.urljoin(url, response.headers["Location"])
            connection.close()
            continue
        if response.status >= 400:
            connection.close()
            raise HTTPError(response.status, url)
        if offset and response.status != 206:
            connection.close()
            message = f"{url} ignores Range requests"
            raise OSError(message)
        return response
    message = f"Too many redirects for {url}"
    raise OSError(message)


def head(url: str) -> tuple[int | None, str | None]:
    """Announced size and Last-Modified date (YYYYMMDD); None when the server hides them."""
    try:
        with open_url(url, "HEAD") as response:
            length = response.headers.get("Content-Length")
            modified = response.headers.get("Last-Modified")
    except OSError:
        return None, None
    day = parsedate_to_datetime(modified).strftime("%Y%m%d") if modified else None
    return (int(length) if length else None), day


def remote_size(s3: BaseClient, key: str) -> int | None:
    try:
        return s3.head_object(Bucket=BUCKET, Key=key)["ContentLength"]
    except ClientError:
        return None


def collect(s3: BaseClient, source: Source, today: str) -> Entry:
    size, modified = head(source["url"])
    version = source.get("version") or modified or today
    compress = source.get("gzip", False)
    suffix = ".gz" if compress else ""
    key = f"raw/{source['dataset']}/{version}/{source['filename']}{suffix}"
    entry: Entry = {
        "source": source["source"],
        "title": source["title"],
        "source_url": source["url"],
        "key": key,
        "last_modified": modified or "",
        "gzip": compress,
    }
    stored = remote_size(s3, key)
    if stored is not None and (size is None or compress or stored == size):
        return entry | {"size": stored, "status": "skipped"}
    if source["url"].startswith(MELODI):
        with MELODI_LOCK:
            return download(s3, source, entry, size)
    return download(s3, source, entry, size)


def download(s3: BaseClient, source: Source, entry: Entry, size: int | None) -> Entry:
    """Stream one source to `entry["key"]`, checking the announced size when there is one."""
    key = entry["key"]
    compress = entry["gzip"]
    for attempt in range(1, ATTEMPTS + 1):
        try:
            response = ResumingReader(source["url"])
            try:
                reader = HashingReader(response)
                body = GzipReader(reader) if compress else reader
                s3.upload_fileobj(body, BUCKET, key, Config=TRANSFER)
            finally:
                response.close()
            if size is not None and reader.size != size:
                s3.delete_object(Bucket=BUCKET, Key=key)
                message = f"expected {size} bytes, received {reader.size}"
                raise OSError(message)
            return entry | {
                "size": reader.size,
                "sha256": reader.digest.hexdigest(),
                "status": "uploaded",
            }
        except (OSError, ClientError, http.client.HTTPException) as error:
            if attempt == ATTEMPTS:
                return entry | {"status": "failed", "error": f"{type(error).__name__}: {error}"}
            time.sleep(10 * attempt)
    raise AssertionError


def client() -> BaseClient:
    return boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        region_name="auto",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    )


type Progress = Callable[[int, int], None]


def collect_entries[T](
    work: Callable[[T], Entry],
    items: Sequence[T],
    workers: int,
    progress: Progress | None = None,
) -> list[Entry]:
    if progress is not None:
        progress(0, len(items))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, item) for item in items]
        if progress is not None:
            for completed, _ in enumerate(as_completed(futures), start=1):
                progress(completed, len(futures))
        return [future.result() for future in futures]


def index_manifest(run: str, entries: list[Entry]) -> None:
    """Copy a run manifest to MongoDB, one document per file; a rerun replaces them."""
    timestamp_format = "%Y%m%dT%H%M%S.%fZ" if "." in run else "%Y%m%dT%H%M%SZ"
    run_at = datetime.strptime(run, timestamp_format).replace(tzinfo=UTC)
    docs = [e | {"_id": f"{run}/{e['key']}", "run": run, "run_at": run_at} for e in entries]
    with MongoClient(os.environ["MONGODB_URI"], timeoutMS=10_000) as mongo:
        collection = mongo["homepedia"]["manifests"]
        collection.create_index([("key", ASCENDING), ("run_at", DESCENDING)])
        collection.create_index([("source", ASCENDING), ("status", ASCENDING)])
        collection.create_index([("run_at", DESCENDING), ("_id", DESCENDING)])
        collection.create_index(
            [("source", ASCENDING), ("run_at", DESCENDING), ("_id", DESCENDING)]
        )
        collection.create_index([("run", ASCENDING)])
        if docs:
            collection.bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs])


def report(s3: BaseClient, started: datetime, entries: list[Entry]) -> str:
    """Write the run manifest to R2, then MongoDB, and print one line per file."""
    run = started.strftime("%Y%m%dT%H%M%S.%fZ")
    manifest = f"raw/_manifests/{run}.json"
    body = json.dumps(entries, ensure_ascii=False, indent=2).encode()
    s3.put_object(Bucket=BUCKET, Key=manifest, Body=body, ContentType="application/json")
    lines = [f"{e['status']:8} {e.get('size', 0) / 1e6:9.1f} MB  {e['key']}" for e in entries]
    lines += [f"failed   {e['key']}: {e['error']}" for e in entries if e["status"] == "failed"]
    lines.append(f"manifest {manifest}")
    # The R2 manifest is the reference: a MongoDB outage must not fail the run.
    try:
        index_manifest(run, entries)
        lines.append("manifest copied to MongoDB homepedia.manifests")
    except PyMongoError as error:
        lines.append(f"MongoDB copy failed ({error}): rerun scripts/ingestion/sync_manifests.py")
    sys.stdout.write("\n".join(lines) + "\n")
    return run


def main() -> None:
    wanted = set(sys.argv[1:])
    sources: list[Source] = json.loads(SOURCES.read_text())
    selected = [s for s in sources if not wanted or s["source"] in wanted]
    s3 = client()
    started = datetime.now(UTC)
    today = started.strftime("%Y%m%d")
    entries = collect_entries(lambda source: collect(s3, source, today), selected, workers=4)
    report(s3, started, entries)


if __name__ == "__main__":
    main()
