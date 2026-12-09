"""Read the HWP 5 FileHeader, BodyText record streams and OLE summary properties."""

from __future__ import annotations

import re
import struct
import zlib
from collections import defaultdict, deque
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import olefile

from .model import Cell, Document, DocumentError, Table, cell_text, make_table


_PARA_HEADER = 66
_PARA_TEXT = 67
_CTRL_HEADER = 71
_LIST_HEADER = 72
_TABLE = 77
_TABLE_ID = b" lbt"  # HWP stores four-character control IDs in little-endian order.
_MAX_SECTION_BYTES = 64 * 1024 * 1024
_CONTENT_RECORDS = {_PARA_TEXT, _CTRL_HEADER, _LIST_HEADER, _TABLE}
_SINGLE_CONTROLS = {10: "\n", 24: "-", 30: " ", 31: " "}


@dataclass(slots=True)
class _Record:
    tag: int
    data: bytes
    children: list[_Record] = field(default_factory=list)


def _record_roots(data: bytes) -> Iterator[_Record]:
    """Yield a tree per top-level record, usually a single body paragraph."""
    stack: list[_Record] = []
    offset = 0
    while offset < len(data):
        header = struct.unpack_from("<I", data, offset)[0]
        offset += 4
        tag, level, size = header & 0x3FF, (header >> 10) & 0x3FF, header >> 20
        if size == 0xFFF:
            size = struct.unpack_from("<I", data, offset)[0]
            offset += 4
        if size > len(data) - offset:
            raise DocumentError("Corrupt HWP: truncated body record.")
        if level > len(stack) or level > 128:
            raise DocumentError("Invalid or excessively nested HWP body records.")
        if level == 0 and stack:
            yield stack[0]
        del stack[level:]
        # Formatting, geometry and images do not need a copy of their payload.
        payload = data[offset : offset + size] if tag in _CONTENT_RECORDS else b""
        node = _Record(tag, payload)
        if stack:
            stack[-1].children.append(node)
        stack.append(node)
        offset += size
    if stack:
        yield stack[0]


def _text_parts(data: bytes) -> Iterator[str | bytes]:
    """Yield UTF-16 text and references to controls at their position in the text."""
    if len(data) % 2:
        raise DocumentError("Corrupt HWP: incomplete UTF-16 paragraph text.")
    start = offset = 0
    while offset < len(data):
        code = data[offset]
        if data[offset + 1] or code >= 32:
            offset += 2
            continue
        if start < offset:
            yield data[start:offset].decode("utf-16-le")
        # Inline and extended controls occupy eight UTF-16 code units each.
        if 1 <= code <= 23 and code not in (10, 13):
            if offset + 16 > len(data):
                raise DocumentError("Corrupt HWP: truncated paragraph control.")
            if code == 9:
                yield "\t"
            else:
                yield data[offset + 2 : offset + 6]
            offset += 16
        else:
            if code in _SINGLE_CONTROLS:
                yield _SINGLE_CONTROLS[code]
            offset += 2
        start = offset
    if start < len(data):
        yield data[start:].decode("utf-16-le")


def _paragraph(node: _Record, doc: Document) -> list[str | Table]:
    doc.paragraph_count += 1
    controls: dict[bytes, deque[int]] = defaultdict(deque)
    remaining: dict[int, _Record] = {}
    for index, child in enumerate(node.children):
        if child.tag == _CTRL_HEADER:
            controls[child.data[:4]].append(index)
            remaining[index] = child

    result: list[str | Table] = []
    words: list[str] = []

    def flush_text() -> None:
        text = "".join(words).strip()
        if text:
            result.append(text)
        words.clear()

    for child in node.children:
        if child.tag != _PARA_TEXT:
            continue
        for part in _text_parts(child.data):
            if isinstance(part, str):
                words.append(part)
            elif controls.get(part):
                index = controls[part].popleft()
                blocks = _blocks(remaining.pop(index), doc)
                if blocks:
                    flush_text()
                    result.extend(blocks)
    flush_text()
    for child in remaining.values():
        result.extend(_blocks(child, doc))
    return result


def _table_blocks(control: _Record, doc: Document) -> list[str | Table]:
    table_index = len(doc.tables)
    dimensions = None
    cell_groups: list[tuple[bytes, list[str | Table]]] = []
    before: list[str | Table] = []
    after: list[str | Table] = []
    current = before
    for child in control.children:
        if child.tag == _TABLE:
            dimensions = struct.unpack_from("<HH", child.data, 4)
        elif child.tag == _LIST_HEADER:
            if dimensions is None:
                # Caption placement: 0/2 = left/top, 1/3 = right/bottom.
                current = after if child.data[8] & 1 else before
            else:
                current = []
                cell_groups.append((child.data, current))
            for item in child.children:
                current.extend(_blocks(item, doc))
        else:
            # In HWP the cell's paragraph and list header are usually siblings.
            current.extend(_blocks(child, doc))

    if dimensions is None or not all(dimensions) or not cell_groups:
        raise DocumentError("Corrupt HWP: table dimensions or cell records are missing.")
    cells = []
    for header, blocks in cell_groups:
        column, row, colspan, rowspan = struct.unpack_from("<4H", header, 8)
        cells.append(Cell(row, column, cell_text(blocks), rowspan, colspan))
    table = make_table(cells, *dimensions)
    doc.tables.insert(table_index, table)  # Parent precedes any nested tables.
    return [*before, table, *after]


def _blocks(node: _Record, doc: Document) -> list[str | Table]:
    if node.tag == _PARA_HEADER:
        return _paragraph(node, doc)
    if node.tag == _CTRL_HEADER and node.data[:4] == _TABLE_ID:
        return _table_blocks(node, doc)
    return [block for child in node.children for block in _blocks(child, doc)]


def _section_bytes(ole: olefile.OleFileIO, name: list[str], compressed: bool) -> bytes:
    if ole.get_size(name) > _MAX_SECTION_BYTES:
        raise DocumentError("HWP body section exceeds 64 MiB.")
    raw = ole.openstream(name).read()
    if not compressed:
        return raw
    stream = zlib.decompressobj(-zlib.MAX_WBITS)
    decoded = stream.decompress(raw, _MAX_SECTION_BYTES + 1)
    if len(decoded) > _MAX_SECTION_BYTES:
        raise DocumentError("Expanded HWP body section exceeds 64 MiB.")
    if not stream.eof:
        raise DocumentError("Corrupt HWP: incomplete compressed body section.")
    return decoded


def _summary(ole: olefile.OleFileIO) -> dict[str, str]:
    name = "\x05HwpSummaryInformation"
    if not ole.exists(name):
        return {}
    properties = ole.getproperties(name)
    values = {}
    for key, field_name in (
        (2, "title"), (3, "subject"), (4, "author"), (5, "keywords"), (6, "description")
    ):
        value = properties.get(key)
        if isinstance(value, bytes):
            # SummaryInformation LPSTR values use the property set's code page.
            codepage = properties.get(1, 949)
            try:
                value = value.decode(f"cp{codepage}", errors="replace")
            except LookupError:
                value = value.decode("cp949", errors="replace")
        if isinstance(value, str):
            value = value.partition("\x00")[0].strip()
            if value:
                values[field_name] = value
    return values


def parse_hwp(path: Path) -> Document:
    """Read an unprotected HWP 5 compound file."""
    with path.open("rb") as source:
        if source.read(32).startswith(b"HWP Document File V"):
            raise DocumentError("Unsupported legacy HWP version. Save the file as HWP 5 or HWPX.")
        source.seek(0)
        try:
            with olefile.OleFileIO(source) as ole:
                if not ole.exists("FileHeader"):
                    raise DocumentError("Corrupt HWP: the OLE FileHeader stream is missing.")
                header = ole.openstream("FileHeader").read(40)
                if len(header) < 40 or header[:32].rstrip(b"\x00") != b"HWP Document File":
                    raise DocumentError("Corrupt HWP: invalid HWP FileHeader signature.")
                if header[35] != 5:
                    raise DocumentError(f"Unsupported HWP version {header[35]}. Expected HWP 5.")
                flags = struct.unpack_from("<I", header, 36)[0]
                if flags & ((1 << 1) | (1 << 8)):
                    raise DocumentError("Cannot read an encrypted or password-protected HWP file.")
                if flags & ((1 << 2) | (1 << 4) | (1 << 10)):
                    raise DocumentError("Distribution-protected or DRM-protected HWP files are unsupported.")

                sections = [
                    (int(parts[1][7:]), parts)
                    for parts in ole.listdir()
                    if len(parts) == 2 and parts[0].lower() == "bodytext"
                    and re.fullmatch(r"Section[0-9]+", parts[1], re.IGNORECASE)
                ]
                if not sections:
                    raise DocumentError("Corrupt HWP: no BodyText sections found.")
                doc = Document(metadata=_summary(ole))
                for _, parts in sorted(sections):
                    data = _section_bytes(ole, parts, bool(flags & 1))
                    count_before = doc.paragraph_count
                    for root in _record_roots(data):
                        doc.blocks.extend(_blocks(root, doc))
                    if count_before == doc.paragraph_count:
                        raise DocumentError("Corrupt HWP: body section contains no paragraphs.")
                return doc
        except (OSError, struct.error, IndexError, zlib.error, UnicodeDecodeError) as exc:
            raise DocumentError(f"Corrupt HWP file: {exc}") from exc
