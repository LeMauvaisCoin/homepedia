# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3"]
# ///
"""Self-check of the streaming readers of `collect_files.py`.

Run with `uv run scripts/ingestion/tests/test_readers.py`.
"""

import gzip
import io
import os
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parents[1]))
import collect_files
from collect_files import PIECE, GzipReader, HashingReader, IterReader, ResumingReader


def drain(reader: GzipReader | IterReader, amount: int) -> bytes:
    parts = []
    while chunk := reader.read(amount):
        parts.append(chunk)
    return b"".join(parts)


class Flaky(io.BytesIO):
    """Body that stalls after `PIECE` bytes; the bytes of the stalled read are lost."""

    def read(self, amount: int | None = -1) -> bytes:
        if amount is None or amount < 0 or self.tell() + amount > PIECE:
            raise TimeoutError
        return super().read(amount)


def resumes_after_failed_reconnections() -> None:
    data = os.urandom(3 * PIECE + 5)
    opened: list[int] = []

    def open_url(_url: str, offset: int = 0, timeout: int = 0) -> io.BytesIO:
        opened.append(offset)
        if len(opened) == 2:
            raise TimeoutError
        return Flaky(data[offset:]) if len(opened) == 1 else io.BytesIO(data[offset:])

    with (
        mock.patch.object(collect_files, "open_url", open_url),
        mock.patch.object(collect_files.time, "sleep"),
    ):
        reader = ResumingReader("https://example.test/file")
        # One read larger than the stall point: the bytes read before it must not be lost.
        assert reader.read(len(data) + 1) == data
    assert opened == [0, PIECE, PIECE], opened


def main() -> None:
    resumes_after_failed_reconnections()
    chunks = [b"", b"a", os.urandom(3 << 18), b"", b"tail\n"]
    data = b"".join(chunks)
    for amount in (-1, 7, 1 << 16):
        assert drain(IterReader(iter(chunks)), amount) == data, amount
        source = HashingReader(io.BytesIO(data))
        assert gzip.decompress(drain(GzipReader(source), amount)) == data, amount
        assert source.size == len(data), amount
    assert gzip.decompress(GzipReader(io.BytesIO(b"")).read()) == b""
    sys.stdout.write("readers ok\n")


if __name__ == "__main__":
    main()
