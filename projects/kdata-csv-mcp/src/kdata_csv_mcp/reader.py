"""Streaming access to delimited files with Korean text encodings."""

from __future__ import annotations

import codecs
import csv
import io
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from stat import S_ISREG
from typing import BinaryIO


_ENCODINGS = {"utf-8", "utf-8-sig", "cp949", "euc-kr", "utf-16"}
_DELIMITERS = {
    ",": ",", "\t": "\t", ";": ";", "comma": ",",
    "tab": "\t", "semicolon": ";", r"\t": "\t",
}


@dataclass
class CsvTable:
    encoding: str
    delimiter: str
    columns: list[str]
    rows: Iterator[list[str]]


def _encoding(stream: BinaryIO, requested: str, *, page_only: bool) -> str:
    prefix = stream.read(4)
    stream.seek(0)
    if requested.lower() != "auto":
        try:
            name = codecs.lookup(requested).name.replace("_", "-")
        except LookupError:
            name = ""
        if name not in _ENCODINGS:
            raise ValueError("Unsupported encoding. Use auto, utf-8, utf-8-sig, cp949, euc-kr or utf-16.")
        if name == "utf-8" and prefix.startswith(codecs.BOM_UTF8):
            return "utf-8-sig"
        return name
    if prefix.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):
        raise ValueError("Unsupported UTF-32 encoding. Save the file as UTF-8 or UTF-16.")
    if prefix.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if prefix.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return "utf-16"

    chunk_size = 64 * 1024
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        sample = stream.read(chunk_size)
        decoder.decode(sample)
        if page_only and not sample.isascii():
            # A hard CP949 error rules it out for the entire file. A trailing
            # lead byte may still be valid once the next chunk arrives.
            try:
                codecs.getincrementaldecoder("cp949")().decode(sample, final=False)
            except UnicodeDecodeError:
                return "utf-8"
        while chunk := stream.read(chunk_size):
            decoder.decode(chunk)
        decoder.decode(b"", final=True)
        return "utf-8"
    except UnicodeDecodeError:
        return "cp949"
    finally:
        stream.seek(0)


def _delimiter(stream: io.TextIOWrapper, requested: str, path: Path) -> str:
    if requested.lower() != "auto":
        try:
            return _DELIMITERS[requested.lower()]
        except KeyError:
            raise ValueError("Unsupported delimiter. Use auto, comma, tab or semicolon.") from None

    sample = stream.read(32 * 1024)
    stream.seek(0)
    # Parse each candidate so punctuation inside a quoted header stays in its field.
    readers = {}
    for separator in (",", "\t", ";"):
        reader = csv.reader(io.StringIO(sample, newline=""), delimiter=separator)
        readers[separator] = (row for row in reader if row)
    widths = {separator: len(next(rows, [])) for separator, rows in readers.items()}
    candidates = [char for char, width in widths.items() if width > 1]
    if not candidates:
        candidates = list(widths)
    elif len(candidates) == 1:
        return candidates[0]
    try:
        return csv.Sniffer().sniff(sample, delimiters="".join(candidates)).delimiter
    except csv.Error:
        fallback = "\t" if path.suffix.lower() == ".tsv" else ","
        if not any(width > 1 for width in widths.values()):
            return fallback
        # Ragged input can defeat Sniffer. A comma in a semicolon-delimited
        # header is weak evidence if no data records have that header's width.
        scores = {}
        for separator in candidates:
            sizes = [len(row) for row in readers[separator]]
            width = widths[separator]
            agreement = sizes.count(width) / len(sizes) if sizes else 0
            scores[separator] = (agreement, width, separator == fallback)
        return max(candidates, key=scores.__getitem__)


@contextmanager
def open_table(file_path: str, encoding: str, delimiter: str, *, page_only: bool = False) -> Iterator[CsvTable]:
    """Expose raw field strings and skip only records that have zero fields."""
    path = Path(file_path).expanduser()
    chosen_encoding = encoding
    try:
        if not S_ISREG(path.stat().st_mode):
            raise ValueError(f"Expected a regular file: {path}")
        with path.open("rb") as raw:
            chosen_encoding = _encoding(raw, encoding, page_only=page_only)
            with io.TextIOWrapper(raw, encoding=chosen_encoding, newline="") as stream:
                separator = _delimiter(stream, delimiter, path)
                reader = csv.reader(stream, delimiter=separator, strict=True)
                rows = (row for row in reader if row)
                try:
                    yield CsvTable(chosen_encoding, separator, next(rows, []), rows)
                except csv.Error as exc:
                    raise ValueError(f"Invalid CSV near physical line {reader.line_num}: {exc}") from exc
    except UnicodeError as exc:
        raise ValueError(f"Cannot decode {path.name} as {chosen_encoding}: {exc}") from exc
    except FileNotFoundError as exc:
        raise ValueError(f"File not found: {path}") from exc
    except OSError as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
