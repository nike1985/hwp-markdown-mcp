# hwp-markdown-mcp

[한국어 문서 (README.ko.md)](README.ko.md)

`hwp-markdown-mcp` is a local Model Context Protocol (MCP) server that lets Claude and other MCP clients read Korean Hangul Word Processor documents. Give the client a file path to convert the document to Markdown, extract its tables, or inspect its metadata.

## Try it with a sample document

1. Download the [desktop extension](https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp-markdown-mcp.mcpb). In Claude Desktop, open **Settings → Desktop app → Extensions → Manage → Advanced settings → Install Extension** and select the downloaded file. The extension uses the uv runtime and downloads its locked dependencies on first launch. [Claude Desktop instructions](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)
2. Save the [quarterly report sample](https://raw.githubusercontent.com/nike1985/hwp-markdown-mcp/v0.1.1/examples/quarterly-report.hwpx) to your computer. In Claude, ask “Use `extract_hwp_tables` to return the table from this file as JSON” and give its absolute local path.
3. Compare the result with the report. The amount in the row labeled `자료 | 원본` is `120`. [Expected Markdown](examples/quarterly-report.md)

## Supported documents

- **HWPX (`.hwpx`)** — Reads the XML inside the document package using the Python standard library. Paragraphs, headings and lists with recognizable styles, and tables appear in reading order.
- **HWP 5 (`.hwp`)** — Reads OLE streams with `olefile` and extracts body paragraphs and tables from compressed or uncompressed sections. For password-protected, DRM-protected or distribution-protected HWP files, supply an unprotected copy. For older pre-OLE HWP versions, save a copy as HWPX in Hancom Office.
- **Tables** — The first row becomes the Markdown header. A merged cell's text occupies its top-left position, with empty strings in the covered positions. Nested tables appear row by row inside the parent cell and as separate grids in the table extraction tool. JSON preserves rows, columns and cell text for processing.

The parser accepts up to 64 MiB per HWP body section. For HWPX, the XML files it reads can total up to 128 MiB after decompression. Each table can contain up to 1,000,000 grid positions, including positions inside merged cells.

## Run with uv

Install uv, which includes `uvx`. The following command runs the wheel from the v0.1.1 GitHub release in an isolated environment. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp_markdown_mcp-0.1.1-py3-none-any.whl hwp-markdown-mcp
```

The server uses standard input and output for MCP and waits for a client. The configurations below launch it automatically. To run from a local source checkout, open a terminal in the project directory and run

```sh
uv sync
uv run hwp-markdown-mcp
```

## Claude Desktop

Open **Settings → Developer → Edit Config**. Add `hwp-markdown-mcp` to `mcpServers` in `claude_desktop_config.json`, preserving any existing servers. Save the file and fully restart Claude Desktop.

```json
{
  "mcpServers": {
    "hwp-markdown-mcp": {
      "command": "uvx",
      "args": [
        "--from",
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp_markdown_mcp-0.1.1-py3-none-any.whl",
        "hwp-markdown-mcp"
      ]
    }
  }
}
```

If Desktop cannot find `uvx`, set `command` to the absolute path to the `uvx` executable.

## Claude Code

Register the server in the project where you use Claude Code and check its status.

```sh
claude mcp add --transport stdio hwp-markdown-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp_markdown_mcp-0.1.1-py3-none-any.whl hwp-markdown-mcp
claude mcp get hwp-markdown-mcp
```

In either client, try “Extract the tables from `/absolute/path/to/report.hwpx` as JSON.” Use the absolute path of a document the server process can read.

## Tools

| Tool | Result |
| --- | --- |
| `convert_hwp_to_markdown(file_path)` | The document body as a Markdown string, including tables in context. |
| `extract_hwp_tables(file_path, format="markdown")` | All tables as a Markdown string or, with `format="json"`, a JSON string. With no tables, the result is an empty string or `[]`, respectively. |
| `get_hwp_info(file_path)` | An object containing `format` (`HWPX` or `HWP`), `size_bytes`, `paragraph_count` (including cell paragraphs), `table_count` and `metadata`. Metadata fields such as `title` and `author` appear when available. |

For example, the JSON result for a document containing one two-column table has three array levels (tables, rows, cells).

```json
[[["항목", "수량"], ["연필", "3"]]]
```

## Related tools

These local MCP servers ship independently from this repository.

- [kdata-csv-mcp](projects/kdata-csv-mcp/README.md) reads Korean CSV and TSV files, including CP949 exports, and previews or searches rows without dropping leading zeros.
- [sami-transcript-mcp](projects/sami-transcript-mcp/README.md) reads Korean SAMI and SRT subtitles and returns searchable, timestamped cues by language track.
- [pptx-notes-mcp](projects/pptx-notes-mcp/README.md) reads and searches a PowerPoint deck's speaker notes with their original slide numbers.

## Development

```sh
uv sync
uv run pytest
uv build
```

The tests generate their sample documents locally. For contribution guidelines, see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Copyright © 2026 nike1985. [MIT License](LICENSE)
