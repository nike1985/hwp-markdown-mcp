# pptx-notes-mcp

[한국어 문서](README.ko.md)

Read the speaker notes in a local PowerPoint presentation (`.pptx`) from Claude or another MCP client. Look up a phrase you plan to say, or pull the notes for a rehearsal slide by slide.

## Run with uv and Claude Code

Install uv, then run the v0.1.2 GitHub release wheel. The server communicates over standard input and output. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/pptx-notes-mcp-v0.1.2/pptx_notes_mcp-0.1.2-py3-none-any.whl pptx-notes-mcp
```

To have Claude Code launch the server, register it in your project.

```sh
claude mcp add --transport stdio pptx-notes-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/pptx-notes-mcp-v0.1.2/pptx_notes_mcp-0.1.2-py3-none-any.whl pptx-notes-mcp
```

## Claude Desktop

In **Settings → Developer → Edit Config**, add this entry to `mcpServers` in `claude_desktop_config.json`. Save and restart Claude Desktop.

```json
{
  "mcpServers": {
    "pptx-notes-mcp": {
      "command": "uvx",
      "args": [
        "--from",
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/pptx-notes-mcp-v0.1.2/pptx_notes_mcp-0.1.2-py3-none-any.whl",
        "pptx-notes-mcp"
      ]
    }
  }
}
```

## Tools

| Tool | What it returns |
| --- | --- |
| `inspect_presentation` | Presentation title, total slides, slides with nonempty notes, and hidden slides. |
| `read_slide_notes` | A slide range in presentation order, as Markdown or a JSON string with `slides` and `truncated`. |
| `search_slide_notes` | Slides whose speaker notes contain `query`, ignoring case, with their titles and complete notes. `truncated` indicates further matches. |

All three tools take `file_path` and read both standard PowerPoint presentations and presentations saved as **Strict Open XML Presentation** (`.pptx`). The size limits are 64 MiB on disk and 256 MiB after decompression. The notes field contains only the speaker-notes body. The slide title is provided separately as context. Text on the slide canvas and notes-page footers are excluded from searches.

Search ignores case and matches equivalent Unicode spellings. For example, searching for `질문` finds the word even when the presentation stores its syllables as separate Hangul jamo. Use JSON output to retain indentation, tabs and blank lines when copying rehearsal notes. Slides with only whitespace in their notes return an empty string.

In `read_slide_notes`, `start_slide` and `end_slide` are inclusive and start at 1. The result includes slides with empty notes. Both reading and searching include hidden slides by default. Set `include_hidden` to `false` to skip them and retain the deck's original slide numbers.

## Speaker notes example

Download the sample deck and replace `/data/briefing.pptx` with its absolute path in your MCP client. [Sample presentation](examples/briefing.pptx)

The sample contains three slides. Slide 2 is hidden and slide 3 has no notes. To find a mention of a question on the visible slides, call `search_slide_notes` with the following arguments.

```json
{"file_path":"/data/briefing.pptx","query":"질문","include_hidden":false}
```

Result

```json
{
  "matches": [
    {
      "slide_number": 1,
      "title": "첫 모임",
      "notes": "오늘의 목표를 한 문장으로 소개합니다.\n참가자에게 가장 궁금한 질문을 하나 받습니다.",
      "hidden": false
    }
  ],
  "truncated": false
}
```

To rehearse slides 2–3 without hidden slides, call `read_slide_notes`. Its Markdown output keeps the original number for the remaining slide.

```json
{"file_path":"/data/briefing.pptx","start_slide":2,"end_slide":3,"include_hidden":false}
```

```markdown
## Slide 3 — 마무리

*No speaker notes.*
```

## Development

From the repository root, run

```sh
cd projects/pptx-notes-mcp
uv sync
uv run pytest
uv build
```

## License

Copyright © 2026 nike1985. [MIT License](LICENSE)
