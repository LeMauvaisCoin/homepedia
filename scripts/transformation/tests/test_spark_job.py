# /// script
# requires-python = ">=3.13"
# dependencies = ["openpyxl==3.1.5"]
# ///
"""Self-check of the two file readers of `spark_job.py`: workbooks and dBASE tables.

Run with `uv run scripts/transformation/tests/test_spark_job.py`.
"""

import struct
import sys
import tempfile
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parents[1]))
from spark_job import dbf_rows, sheet_rows


def check_readers() -> None:
    """A sheet is read under the given names from the given row; a dBASE table as text."""
    with tempfile.TemporaryDirectory() as directory:
        book = openpyxl.Workbook()
        sheet = book.create_sheet("APL 2024")
        for row in (["A title"], [], ["Code", "Name", "APL"], ["01001", "Abergement", 1.953]):
            sheet.append(row)
        # Without the extension, as the job downloads it.
        path = Path(directory) / "download"
        book.save(path)
        source = {"sheet": "APL 2024", "skip": 3, "columns": ["code", "name"]}
        assert list(sheet_rows(path, source)) == [["code", "name"], ("01001", "Abergement")]

        # A 4-byte name and a 6-byte code in Latin-1; the first record is flagged deleted.
        fields = [(b"NOM", 4), (b"INSEE", 6)]
        header = 32 + 32 * len(fields) + 1
        table = struct.pack("<4xIHH20x", 2, header, 1 + sum(size for _, size in fields))
        for name, size in fields:
            table += name.ljust(11, b"\0") + b"C" + b"\0" * 4 + bytes([size]) + b"\0" * 15
        table += b"\r" + b"*Old 99999 " + " Èze 06059 ".encode("latin-1")
        path = Path(directory) / "communes.dbf"
        path.write_bytes(table)
        assert list(dbf_rows(path, "latin-1")) == [["NOM", "INSEE"], ["Èze", "06059"]]


def main() -> None:
    check_readers()
    sys.stdout.write("spark job readers ok\n")


if __name__ == "__main__":
    main()
