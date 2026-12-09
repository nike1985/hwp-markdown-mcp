"""Read-only local CSV tools, served over MCP stdio."""

from __future__ import annotations

import json
from html import escape
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .reader import open_table


mcp = FastMCP("kdata-csv-mcp")
_READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)


def _check_limit(limit: int) -> None:
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000.")


def _markdown(columns: list[str], rows: list[list[str]]) -> str:
    width = max(len(row) for row in [columns, *rows])
    if not width:
        return ""

    def line(row: list[str]) -> str:
        cells = []
        for text in row:
            text = escape(text, quote=False).replace("\\", "\\\\").replace("|", "\\|")
            text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")
            cells.append(text)
        cells.extend([""] * (width - len(row)))
        return "| " + " | ".join(cells) + " |"

    return "\n".join([line(columns), line(["---"] * width), *(line(row) for row in rows)])


@mcp.tool(annotations=_READ_ONLY)
def inspect_csv(file_path: str, encoding: str = "auto", delimiter: str = "auto") -> dict[str, Any]:
    """Identify the encoding, delimiter and headers and count data rows and ragged rows."""
    with open_table(file_path, encoding, delimiter) as table:
        count = ragged = 0
        for row in table.rows:
            count += 1
            if len(row) != len(table.columns):
                ragged += 1
        return {
            "encoding": table.encoding,
            "delimiter": table.delimiter,
            "columns": table.columns,
            "row_count": count,
            "ragged_rows": ragged,
        }


@mcp.tool(annotations=_READ_ONLY)
def preview_csv(
    file_path: str,
    offset: int = 0,
    limit: int = 20,
    format: str = "markdown",
    encoding: str = "auto",
    delimiter: str = "auto",
) -> str:
    """Read a page of raw data rows, using a zero-based offset, as Markdown or JSON."""
    _check_limit(limit)
    if offset < 0:
        raise ValueError("offset must be zero or greater.")
    if format not in {"markdown", "json"}:
        raise ValueError("Unsupported preview format. Choose markdown or json.")
    with open_table(file_path, encoding, delimiter, page_only=(format == "markdown")) as table:
        rows = []
        total = 0
        for total, row in enumerate(table.rows, start=1):
            if total > offset:
                rows.append(row)
                if len(rows) == limit:
                    break
        if format == "markdown":
            return _markdown(table.columns, rows)
        total += sum(1 for _ in table.rows)
        return json.dumps({"columns": table.columns, "rows": rows, "offset": offset,
                           "total_rows": total}, ensure_ascii=False)


@mcp.tool(annotations=_READ_ONLY)
def search_csv(
    file_path: str,
    query: str,
    column: str | None = None,
    limit: int = 20,
    encoding: str = "auto",
    delimiter: str = "auto",
) -> dict[str, Any]:
    """Find literal case-insensitive substrings in any field or one uniquely named column."""
    _check_limit(limit)
    if not query:
        raise ValueError("query must be a nonempty string.")
    needle = query.casefold()
    with open_table(file_path, encoding, delimiter) as table:
        index = None
        if column is not None:
            indices = [i for i, name in enumerate(table.columns) if name == column]
            if not indices:
                raise ValueError(f"Unknown column: {column!r}. Use inspect_csv to list column names.")
            if len(indices) > 1:
                raise ValueError(f"Ambiguous duplicate column: {column!r}. Omit column to search all fields.")
            index = indices[0]
        matches = []
        truncated = False
        for row_number, row in enumerate(table.rows, start=1):
            fields = row if index is None else row[index : index + 1]
            if any(needle in field.casefold() for field in fields):
                if len(matches) == limit:
                    truncated = True
                    break
                matches.append({"row_number": row_number, "values": row})
        return {"columns": table.columns, "matches": matches, "truncated": truncated}


def main() -> None:
    mcp.run(transport="stdio")
