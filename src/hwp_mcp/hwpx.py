"""Read the package, paragraph styles and section XML of an HWPX document."""

from __future__ import annotations

import posixpath
import re
import zipfile
import zlib
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from .model import Cell, Document, DocumentError, Table, cell_text, make_table

_SECTION = re.compile(r"(?:^|/)section(\d+)\.xml$", re.IGNORECASE)
_DEFAULT_SECTION = re.compile(r"Contents/section(\d+)\.xml", re.IGNORECASE)
_HEADING_STYLE = re.compile(r"(?:heading|outline|제목|개요)\s*(10|[1-9])", re.IGNORECASE)
_INLINE = {
    "lineBreak": "\n",
    "tab": "\t",
    "nbSpace": " ",
    "fwSpace": "\u3000",
    "hyphen": "-",
}


def _tag(node: ET.Element) -> str:
    return node.tag.rsplit("}", 1)[-1]


def _child(node: ET.Element, name: str) -> ET.Element | None:
    return next((child for child in node if _tag(child) == name), None)


def _nodes(container: ET.Element) -> Iterator[ET.Element]:
    """Visit content in reading order, handing each paragraph/table to one owner."""
    for node in container:
        name = _tag(node)
        if name in {"p", "tbl", "t"} or name in _INLINE:
            yield node
        elif name == "switch":
            # Use the standard fallback for extensions we do not implement.
            branch = _child(node, "default")
            if branch is None:
                branch = _child(node, "case")
            if branch is not None:
                yield from _nodes(branch)
        else:
            yield from _nodes(node)


def _text(node: ET.Element) -> str:
    pieces = [node.text or ""]
    for child in node:
        pieces.append(_INLINE.get(_tag(child), "") + (child.tail or ""))
    return "".join(pieces)


def _style_prefix(name: str) -> str:
    name = name.strip().lower()
    match = _HEADING_STYLE.fullmatch(name)
    if match:
        return "#" * min(int(match[1]), 6) + " "
    if name in {"title", "heading", "제목", "문서 제목"}:
        return "# "
    if name in {"subtitle", "부제", "부제목"}:
        return "## "
    if name in {"list bullet", "글머리표"}:
        return "- "
    if name in {"list number", "문단 번호"}:
        return "1. "
    return ""


class _Styles:
    def __init__(self, header: ET.Element | None):
        self.paragraphs: dict[str, str] = {}
        self.styles: dict[str, tuple[str, str]] = {}
        if header is None:
            return
        for node in header.iter():
            if _tag(node) == "style":
                prefix = _style_prefix(node.get("name", "")) or _style_prefix(
                    node.get("engName", "")
                )
                self.styles[node.get("id", "")] = (prefix, node.get("paraPrIDRef", ""))
            elif _tag(node) == "paraPr":
                # Newer heading levels can be inside an hp:switch case with a
                # compatibility fallback of NONE for older versions of Hangul.
                heading = next(
                    (child for child in node.iter() if _tag(child) == "heading"), None
                )
                if heading is None:
                    continue
                kind = heading.get("type", "").upper()
                level = max(0, int(heading.get("level", "0")))
                if kind == "OUTLINE":
                    prefix = "#" * min(level + 1, 6) + " "
                elif kind in {"BULLET", "NUMBER"}:
                    prefix = "    " * min(level, 9) + ("- " if kind == "BULLET" else "1. ")
                else:
                    prefix = ""
                self.paragraphs[node.get("id", "")] = prefix

    def prefix(self, paragraph: ET.Element) -> str:
        name_prefix, shape = self.styles.get(paragraph.get("styleIDRef", ""), ("", ""))
        return self.paragraphs.get(paragraph.get("paraPrIDRef", shape), "") or name_prefix


class _Body:
    def __init__(self, document: Document, styles: _Styles):
        self.doc = document
        self.styles = styles

    def blocks(self, container: ET.Element, *, in_cell: bool = False) -> Iterator[str | Table]:
        for node in _nodes(container):
            if _tag(node) == "p":
                yield from self._paragraph(node, in_cell)
            elif _tag(node) == "tbl":
                yield from self._table_blocks(node, in_cell)

    def _paragraph(self, node: ET.Element, in_cell: bool) -> Iterator[str | Table]:
        self.doc.paragraph_count += 1
        prefix = "" if in_cell else self.styles.prefix(node)
        pieces: list[str] = []
        for item in _nodes(node):
            name = _tag(item)
            if name == "t":
                pieces.append(_text(item))
            elif name in _INLINE:
                pieces.append(_INLINE[name])
            else:
                text = "".join(pieces).strip()
                if text:
                    yield prefix + text
                    prefix = ""
                pieces.clear()
                if name == "tbl":
                    yield from self._table_blocks(item, in_cell)
                else:
                    yield from self._paragraph(item, in_cell)
        text = "".join(pieces).strip()
        if text:
            yield prefix + text

    def _table_blocks(self, node: ET.Element, in_cell: bool) -> Iterator[str | Table]:
        caption = _child(node, "caption")
        caption_first = caption is not None and caption.get("side") in {"TOP", "LEFT"}
        if caption_first:
            yield from self.blocks(caption, in_cell=in_cell)
        yield self._table(node)
        if caption is not None and not caption_first:
            yield from self.blocks(caption, in_cell=in_cell)

    def _table(self, node: ET.Element) -> Table:
        index = len(self.doc.tables)
        cells = []
        rows = (child for child in node if _tag(child) == "tr")
        for row_number, row in enumerate(rows):
            next_column = 0
            for cell in (child for child in row if _tag(child) == "tc"):
                addr = _child(cell, "cellAddr")
                span = _child(cell, "cellSpan")
                row_index, column_index = row_number, next_column
                if addr is not None:
                    row_index = int(addr.get("rowAddr", row_number))
                    column_index = int(addr.get("colAddr", next_column))
                height = int(span.get("rowSpan", "1")) if span is not None else 1
                width = int(span.get("colSpan", "1")) if span is not None else 1
                text = cell_text(self.blocks(cell, in_cell=True))
                cells.append(Cell(row_index, column_index, text, height, width))
                next_column = column_index + width
        table = make_table(cells, int(node.get("rowCnt", "0")), int(node.get("colCnt", "0")))
        self.doc.tables.insert(index, table)
        return table


def _metadata(package: ET.Element) -> dict[str, str]:
    metadata = _child(package, "metadata")
    if metadata is None:
        return {}
    result = {}
    for node in metadata:
        key = node.get("name", "") if _tag(node) == "meta" else _tag(node)
        key = key.strip().lower()
        value = "".join(node.itertext()).strip()
        if not value:
            attribute = node.get("content", "").strip()
            value = "" if attribute == "text" else attribute
        if key and value:
            result["author" if key in {"creator", "author"} else key] = value
    return result


def _reading_order(package: ET.Element, names: set[str]) -> list[str]:
    """Resolve the OPF spine; HWPX producers use both package- and root-relative hrefs."""
    manifest: dict[str, str] = {}
    order = []
    for item in package.iter():
        if _tag(item) == "item":
            href = unquote(item.get("href", "")).removeprefix("./")
            relative = posixpath.normpath(posixpath.join("Contents", href))
            manifest[item.get("id", "")] = href if href in names else relative
    for item in package.iter():
        if _tag(item) == "itemref":
            ref = item.get("idref", "")
            filename = manifest.get(ref, "")
            if _SECTION.search(filename) or re.fullmatch(r"section\d+", ref, re.I):
                if filename not in names:
                    raise DocumentError(f"Missing HWPX section in package: {ref}")
                order.append(filename)
    return order


class _Package:
    def __init__(self, archive: zipfile.ZipFile):
        self.archive = archive
        self.total_size = 0

    def xml(self, name: str) -> ET.Element:
        info = self.archive.getinfo(name)
        if info.flag_bits & 1:
            raise DocumentError("Encrypted HWPX documents are unsupported.")
        self.total_size += info.file_size
        if self.total_size > 128 * 1024 * 1024:
            raise DocumentError("HWPX XML exceeds the 128 MiB parsing limit.")
        try:
            with self.archive.open(info) as stream:
                return ET.parse(stream).getroot()
        except (ET.ParseError, LookupError) as exc:
            raise DocumentError(f"Invalid HWPX XML in {name}: {exc}") from exc


def parse_hwpx(path: Path) -> Document:
    """Convert the body of a ZIP/XML HWPX document to ordered content blocks."""
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            package = _Package(archive)
            if "META-INF/manifest.xml" in names:
                container = package.xml("META-INF/manifest.xml")
                if any(_tag(n) in {"encryption-data", "encryptionData"} for n in container.iter()):
                    raise DocumentError("Encrypted HWPX documents are unsupported.")
            document = Document()
            sections = []
            if "Contents/content.hpf" in names:
                content = package.xml("Contents/content.hpf")
                document.metadata.update(_metadata(content))
                sections = _reading_order(content, names)
            if not sections:
                numbered = [
                    (int(match[1]), name)
                    for name in names
                    if (match := _DEFAULT_SECTION.fullmatch(name))
                ]
                sections = [name for _, name in sorted(numbered)]
            if not sections:
                raise DocumentError("Invalid HWPX document: no section XML files found.")
            header = package.xml("Contents/header.xml") if "Contents/header.xml" in names else None
            body = _Body(document, _Styles(header))
            for section in sections:
                root = package.xml(section)
                if _tag(root) not in {"sec", "section"}:
                    raise DocumentError(f"Invalid HWPX section root in {section}: {_tag(root)}")
                document.blocks.extend(body.blocks(root))
            return document
    except DocumentError:
        raise
    except (
        zipfile.BadZipFile, zlib.error, EOFError, ValueError,
        RecursionError, NotImplementedError,
    ) as exc:
        raise DocumentError(f"Invalid or unsupported HWPX document: {exc}") from exc
