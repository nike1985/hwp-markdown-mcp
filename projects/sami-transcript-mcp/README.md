# sami-transcript-mcp

[한국어 문서](README.ko.md)

Read and search local SAMI (`.smi`, `.sami`) and SubRip (`.srt`) subtitles from an MCP client. Select a language track or time range and retrieve just the captions you need, with their original timing.

## Run with uv and Claude Code

Install uv, then run the v0.1.2 GitHub release wheel. The server communicates over standard input and output. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.2/sami_transcript_mcp-0.1.2-py3-none-any.whl sami-transcript-mcp
```

To have Claude Code launch the server, register it in your project.

```sh
claude mcp add --transport stdio sami-transcript-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.2/sami_transcript_mcp-0.1.2-py3-none-any.whl sami-transcript-mcp
```

## Claude Desktop

In **Settings → Developer → Edit Config**, add this entry to `mcpServers` in `claude_desktop_config.json`. Save and restart Claude Desktop.

```json
{
  "mcpServers": {
    "sami-transcript-mcp": {
      "command": "uvx",
      "args": [
        "--from",
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.2/sami_transcript_mcp-0.1.2-py3-none-any.whl",
        "sami-transcript-mcp"
      ]
    }
  }
}
```

## Tools

| Tool | What it returns |
| --- | --- |
| `inspect_subtitles` | Subtitle format, encoding, available track names, total cue count and counts per track. |
| `read_transcript` | Timestamped Markdown, or a JSON string with `track`, `cues` and `truncated`. Use `start_ms` and `end_ms` to include cues overlapping a time range. |
| `search_subtitles` | Captions in the selected track that contain the query, with start and end times in milliseconds. `truncated` indicates that more matches exist. |

All three tools take `file_path` and accept subtitle files up to 32 MiB. If `track` is omitted for reading or searching, the first track containing text is selected. SRT uses the track name `default`. A SAMI cue with no known end has `end_ms: null` in JSON. The server supports UTF-8, UTF-16 with a BOM, and CP949.

SAMI track names come from the paragraph’s `class`, then its `lang` or `id`. Events must be in time order within each track. The file can interleave languages or store a complete track before starting another. An empty caption paragraph clears its own track. A `SYNC` containing only a bare `&nbsp;` and no paragraph clears previously visible captions across all tracks. A new caption can start at that same time.

SRT accepts whole-second timestamps and fractional seconds with a comma or period. A timing line starts a cue even when the preceding cue has no blank separator. Blank lines inside the dialogue are preserved. A line containing only an integer directly before the next timing line is read as its cue number. The transcript keeps literal sound descriptions such as `<DOOR OPENS>` and strips common formatting tags such as `<i>` and `<font>`.

## Bilingual workshop example

The CP949 workshop sample contains Korean (`KRCC`) and English (`ENCC`) captions. In your MCP client, replace `/data/workshop.smi` with the absolute path of the downloaded file. [Sample SAMI subtitles](examples/workshop.smi)

Call `search_subtitles` to locate the first mention of recording in the Korean track.

```json
{"file_path":"/data/workshop.smi","query":"녹음","track":"KRCC","limit":1}
```

Result

```json
{
  "track": "KRCC",
  "matches": [
    {"start_ms": 2000, "end_ms": 3000, "text": "마이크를 켜고\n녹음을 시작하세요."}
  ],
  "truncated": true
}
```

To read the English caption between 1 and 2 seconds, call `read_transcript`.

```json
{"file_path":"/data/workshop.smi","track":"ENCC","start_ms":1000,"end_ms":2000}
```

```markdown
## ENCC

**00:00:01.000 → 00:00:02.000**  
Today we record sound.
```

## Development

From the repository root, run

```sh
cd projects/sami-transcript-mcp
uv sync
uv run pytest
uv build
```

## License

Copyright © 2026 nike1985. [MIT License](LICENSE)
