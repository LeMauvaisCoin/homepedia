# /// script
# requires-python = ">=3.13"
# dependencies = ["boto3==1.40.70", "pymongo[srv]==4.15.3"]
# ///
"""Self-check of the streaming readers of `collect.py`.

Run with `uv run scripts/bronze/tests/test_readers.py`.
"""

import gzip
import io
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from collect import GzipReader, HashingReader, IterReader


def drain(reader: GzipReader | IterReader, amount: int) -> bytes:
    parts = []
    while chunk := reader.read(amount):
        parts.append(chunk)
    return b"".join(parts)


def main() -> None:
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
