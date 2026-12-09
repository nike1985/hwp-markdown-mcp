"""MCP tools for PowerPoint speaker notes."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import asdict
from html import escape
from unicodedata import normalize

from mcp.server.fastmcp import FastMCP

from .parser import SlideNotes, load_presentation

mcp = FastMCP("pptx-notes-mcp")


def _page(slides: Iterable[SlideNotes], limit: int) -> tuple[list[SlideNotes], bool]:
    if limit < 1:
        raise ValueError("limit must be a positive integer.")
    result = []
    for slide in slides:
        if len(result) == limit:
            return result, True
        result.append(slide)
    return result, False


def _literal(text: str) -> str:
    return re.sub(r"([\\`*_\[\]#|~])", r"\\\1", escape(text, quote=False))


def _markdown(slides: list[SlideNotes], truncated: bool) -> str:
    blocks = []
    for slide in slides:
        heading = f"## Slide {slide.slide_number}"
        if slide.title:
            heading += " — " + _literal(" ".join(slide.title.splitlines()))
        if slide.hidden:
            heading += " (hidden)"
        notes = _literal(slide.notes).replace("\n", "  \n") if slide.notes else "*No speaker notes.*"
        blocks.append(f"{heading}\n\n{notes}")
    if not blocks:
        return "No slides in this selection."
    if truncated:
        blocks.append("Truncated. Increase limit or narrow the slide range.")
    return "\n\n".join(blocks)


@mcp.tool()
def inspect_presentation(file_path: str) -> dict[str, object]:
    """Return core title and total, hidden and nonempty-notes slide counts."""
    deck = load_presentation(file_path)
    return {
        "slide_count": len(deck.slides),
        "noted_slide_count": sum(bool(slide.notes) for slide in deck.slides),
        "hidden_slide_count": sum(slide.hidden for slide in deck.slides),
        "title": deck.title,
    }


@mcp.tool()
def read_slide_notes(
    file_path: str,
    start_slide: int = 1,
    end_slide: int | None = None,
    include_hidden: bool = True,
    format: str = "markdown",
    limit: int = 50,
) -> str:
    """Read slide titles and notes in an inclusive, one-based range as Markdown or JSON.

    Hidden slides retain their original numbers. Empty notes are included.
    """
    if start_slide < 1 or (end_slide is not None and end_slide < start_slide):
        raise ValueError("Expected 1 <= start_slide <= end_slide.")
    output_format = format.strip().lower()
    if output_format not in {"markdown", "json"}:
        raise ValueError("format must be 'markdown' or 'json'.")
    deck = load_presentation(file_path)
    count = len(deck.slides)
    if (start_slide > max(1, count)) or (end_slide is not None and end_slide > count):
        raise ValueError(f"Slide range exceeds the presentation's {count} slides.")
    slides, truncated = _page(
        (s for s in deck.slides[start_slide - 1:end_slide] if include_hidden or not s.hidden),
        limit,
    )
    if output_format == "markdown":
        return _markdown(slides, truncated)
    return json.dumps({"slides": [asdict(s) for s in slides], "truncated": truncated}, ensure_ascii=False)


def _search_key(text: str) -> str:
    # Canonical caseless matching, recomposed so an accent stays part of its letter.
    return normalize("NFC", normalize("NFD", text).casefold())


@mcp.tool()
def search_slide_notes(
    file_path: str, query: str, include_hidden: bool = True, limit: int = 20
) -> dict[str, object]:
    """Find slides whose speaker notes contain a literal, case-insensitive substring."""
    if not query.strip():
        raise ValueError("query must contain non-whitespace text.")
    needle = _search_key(query)
    deck = load_presentation(file_path)
    slides, truncated = _page(
        (s for s in deck.slides if (include_hidden or not s.hidden) and needle in _search_key(s.notes)),
        limit,
    )
    return {"matches": [asdict(s) for s in slides], "truncated": truncated}


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
