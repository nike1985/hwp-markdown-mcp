"""Document blocks and the shared Markdown representation for both formats."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from html import escape


class DocumentError(ValueError):
    """A document cannot be read or represented."""


def _markdown_cell(text: str) -> str:
    text = escape(text.strip(), quote=False)
    text = text.replace("\\", "\\\\").replace("|", "\\|")
    return "<br>".join(text.splitlines())


@dataclass
class Table:
    rows: list[list[str]]

    def markdown(self) -> str:
        if not self.rows or not self.rows[0]:
            return ""
        lines = [
            "| " + " | ".join(_markdown_cell(cell) for cell in row) + " |"
            for row in self.rows
        ]
        lines.insert(1, "| " + " | ".join("---" for _ in self.rows[0]) + " |")
        return "\n".join(lines)


def cell_text(blocks: Iterable[str | Table]) -> str:
    """Render cell paragraphs and nested rows inline. Extraction also returns each nested grid."""
    lines = []
    for block in blocks:
        if isinstance(block, Table):
            lines.extend(" / ".join(row) for row in block.rows)
        else:
            lines.append(block)
    return "\n".join(lines)


@dataclass
class Cell:
    row: int
    column: int
    text: str
    rowspan: int = 1
    colspan: int = 1


def make_table(cells: list[Cell], rows: int = 0, columns: int = 0) -> Table:
    """Place each cell at its anchor, leaving merged and missing positions empty."""
    if rows < 0 or columns < 0:
        raise DocumentError("Invalid table dimensions.")
    for cell in cells:
        if min(cell.row, cell.column) < 0 or min(cell.rowspan, cell.colspan) < 1:
            raise DocumentError("Invalid table cell coordinates or span.")
        rows = max(rows, cell.row + cell.rowspan)
        columns = max(columns, cell.column + cell.colspan)

    if not rows or not columns:
        return Table([])
    # A single pair of dimensions in either file format can describe a huge grid.
    if rows * columns > 1_000_000:
        raise DocumentError("Table exceeds the supported size of 1,000,000 cells.")
    grid = [[""] * columns for _ in range(rows)]
    occupied = bytearray(rows * columns)
    for cell in cells:
        for row in range(cell.row, cell.row + cell.rowspan):
            start = row * columns + cell.column
            end = start + cell.colspan
            if any(occupied[start:end]):
                raise DocumentError("Overlapping table cells.")
            occupied[start:end] = b"\x01" * cell.colspan
        grid[cell.row][cell.column] = cell.text
    return Table(grid)


_LIST_MARKER = re.compile(r"^[ \t]*(?:[-*+]|\d+[.)])\s")


@dataclass
class Document:
    blocks: list[str | Table] = field(default_factory=list)
    tables: list[Table] = field(default_factory=list)
    paragraph_count: int = 0
    metadata: dict[str, str] = field(default_factory=dict)
    size_bytes: int = 0

    def markdown(self) -> str:
        parts: list[str] = []
        previous_list = False
        for block in self.blocks:
            text = block.markdown() if isinstance(block, Table) else block
            if not text.strip():
                continue
            is_list = bool(_LIST_MARKER.match(text))
            if parts:
                parts.append("\n" if previous_list and is_list else "\n\n")
            parts.append(text)
            previous_list = is_list
        return "".join(parts)
