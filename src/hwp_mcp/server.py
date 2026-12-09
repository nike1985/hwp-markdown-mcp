"""The stdio MCP server and its three read-only document tools."""

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .model import DocumentError
from .parser import parse_document


mcp = FastMCP("hwp-markdown-mcp")


@mcp.tool()
def convert_hwp_to_markdown(file_path: str) -> str:
    """Convert a local .hwpx or HWP 5 .hwp document to Markdown in reading order."""
    return parse_document(file_path).markdown()


@mcp.tool()
def extract_hwp_tables(file_path: str, format: str = "markdown") -> str:
    """Extract all tables as Markdown or a JSON array of tables, rows, and cell strings."""
    if format not in {"markdown", "json"}:
        raise DocumentError("Unsupported table format. Choose 'markdown' or 'json'.")
    tables = parse_document(file_path).tables
    if format == "json":
        return json.dumps([table.rows for table in tables], ensure_ascii=False)
    return "\n\n".join(text for table in tables if (text := table.markdown()))


@mcp.tool()
def get_hwp_info(file_path: str) -> dict[str, Any]:
    """Return the format, file size in bytes, paragraph and table counts, and metadata."""
    document = parse_document(file_path)
    return {
        "format": Path(file_path).suffix[1:].upper(),
        "size_bytes": document.size_bytes,
        "paragraph_count": document.paragraph_count,
        "table_count": len(document.tables),
        "metadata": document.metadata,
    }


def main() -> None:
    mcp.run(transport="stdio")
