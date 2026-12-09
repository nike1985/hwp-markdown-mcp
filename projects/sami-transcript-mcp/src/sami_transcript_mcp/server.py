"""A stdio MCP server for local, time-aligned subtitle transcripts."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import asdict
from html import escape

from mcp.server.fastmcp import FastMCP

from .parser import Cue, load_subtitles

mcp = FastMCP("sami-transcript-mcp")


def _page(cues: Iterable[Cue], limit: int) -> tuple[list[Cue], bool]:
    if limit < 1:
        raise ValueError("limit must be a positive integer.")
    result = []
    for cue in cues:
        if len(result) == limit:
            return result, True
        result.append(cue)
    return result, False


def _timestamp(time: int | None) -> str:
    if time is None:
        return "open end"
    seconds, milliseconds = divmod(time, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{milliseconds:03}"


def _literal(text: str) -> str:
    # Preserve subtitle punctuation as text, including literal Markdown and HTML.
    return re.sub(r"([\\`*_{}\[\]#|~])", r"\\\1", escape(text, quote=False))


@mcp.tool()
def inspect_subtitles(file_path: str) -> dict[str, object]:
    """Identify the subtitle format, text encoding, text-bearing tracks and cue counts."""
    document = load_subtitles(file_path)
    counts = {name: len(cues) for name, cues in document.tracks.items()}
    return {
        "format": document.format,
        "encoding": document.encoding,
        "tracks": list(counts),
        "cue_count": sum(counts.values()),
        "cue_counts": counts,
    }


@mcp.tool()
def read_transcript(
    file_path: str,
    track: str | None = None,
    start_ms: int = 0,
    end_ms: int | None = None,
    format: str = "markdown",
    limit: int = 100,
) -> str:
    """Read cues overlapping [start_ms, end_ms) as timestamped Markdown or JSON.

    Track names ignore case; omitting track selects the first text-bearing track.
    A null cue end is unknown. A truncated result has additional matching cues.
    """
    if start_ms < 0 or (end_ms is not None and end_ms <= start_ms):
        raise ValueError("start_ms must be nonnegative and end_ms must be greater than start_ms.")
    output_format = format.strip().lower()
    if output_format not in {"markdown", "json"}:
        raise ValueError("format must be 'markdown' or 'json'.")
    name, track_cues = load_subtitles(file_path).select(track)
    overlapping = (
        cue for cue in track_cues
        if (cue.end_ms is None or start_ms < cue.end_ms)
        and (end_ms is None or cue.start_ms < end_ms)
    )
    cues, truncated = _page(overlapping, limit)
    if output_format == "json":
        return json.dumps({
            "track": name, "cues": [asdict(cue) for cue in cues], "truncated": truncated,
        }, ensure_ascii=False)
    blocks = [f"## {_literal(name)}"]
    for cue in cues:
        interval = f"**{_timestamp(cue.start_ms)} → {_timestamp(cue.end_ms)}**"
        text = _literal(cue.text).replace("\n", "  \n")
        blocks.append(f"{interval}  \n{text}")
    if not cues:
        blocks.append("No cues in this interval.")
    if truncated:
        blocks.append(f"Truncated after {limit} cues. Increase limit or narrow the time interval.")
    return "\n\n".join(blocks)


@mcp.tool()
def search_subtitles(
    file_path: str, query: str, track: str | None = None, limit: int = 20
) -> dict[str, object]:
    """Find time-aligned cues containing a literal, case-insensitive substring."""
    if not query.strip():
        raise ValueError("query must contain non-whitespace text.")
    name, cues = load_subtitles(file_path).select(track)
    needle = query.casefold()
    matches, truncated = _page((cue for cue in cues if needle in cue.text.casefold()), limit)
    return {"track": name, "matches": [asdict(cue) for cue in matches], "truncated": truncated}


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
