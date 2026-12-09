# sami-transcript-mcp

[한국어 문서](README.ko.md)

Read and search local SAMI (`.smi`, `.sami`) and SubRip (`.srt`) subtitles from an MCP client. Select a language track or time range and retrieve just the captions you need, with their original timing.

## Run with uv and Claude Code

Install uv, then run the v0.1.1 GitHub release wheel. The server communicates over standard input and output. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl sami-transcript-mcp
```

To have Claude Code launch the server, register it in your project.

```sh
claude mcp add --transport stdio sami-transcript-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl sami-transcript-mcp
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
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl",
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

SAMI track names come from the paragraph’s `class`, then its `lang` or `id`. Each track has its own timeline, so clearing an English caption leaves a Korean caption visible until its next event.

SRT accepts whole-second timestamps and fractional seconds with a comma or period. The transcript keeps literal sound descriptions such as `<DOOR OPENS>`, removes common formatting tags such as `<i>` and `<font>`, and preserves line breaks.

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
