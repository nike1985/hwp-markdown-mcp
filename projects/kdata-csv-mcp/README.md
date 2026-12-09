# kdata-csv-mcp

[한국어 문서](README.ko.md)

Read Korean CSV and TSV files directly from a local MCP client. Inspect a file before loading its data, preview a slice as Markdown, or look up matching records. Values stay as text so a library code such as `0017` keeps its leading zeroes.

## Run with uv and Claude Code

Install uv, then run the v0.1.2 GitHub release wheel. The server communicates over standard input and output. [Install uv](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/kdata-csv-mcp-v0.1.2/kdata_csv_mcp-0.1.2-py3-none-any.whl kdata-csv-mcp
```

To have Claude Code launch the server, register it in your project.

```sh
claude mcp add --transport stdio kdata-csv-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/kdata-csv-mcp-v0.1.2/kdata_csv_mcp-0.1.2-py3-none-any.whl kdata-csv-mcp
```

## Claude Desktop

In **Settings → Developer → Edit Config**, add this entry to `mcpServers` in `claude_desktop_config.json`. Save and restart Claude Desktop.

```json
{
  "mcpServers": {
    "kdata-csv-mcp": {
      "command": "uvx",
      "args": [
        "--from",
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/kdata-csv-mcp-v0.1.2/kdata_csv_mcp-0.1.2-py3-none-any.whl",
        "kdata-csv-mcp"
      ]
    }
  }
}
```

## Tools

| Tool | What it returns |
| --- | --- |
| `inspect_csv` | Column names, detected encoding and delimiter, data row count, and number of rows whose width differs from the header. |
| `preview_csv` | A Markdown table by default, or a JSON string with `columns`, `rows`, `offset` and `total_rows`. The offset counts data rows from zero. |
| `search_csv` | Rows containing a literal substring, with one-based data row numbers. Search all columns or pass one exact, unique column name. `truncated` indicates that more matches exist. |

All three tools take `file_path` and can detect UTF-8, CP949 (including EUC-KR text), and UTF-16 with a BOM. To override detection, pass `encoding` or `delimiter` (for example `"cp949"` or `"tab"`). Preview and search accept `limit` from 1 to 1,000.

Markdown previews parse records through the requested page. For a BOM-less file, a UTF-8 prefix that rules out CP949 lets the preview skip scanning the rest for its encoding. An ambiguous prefix can still require a full encoding scan. A preview can succeed even if a later record contains invalid bytes. Use `inspect_csv` to validate the whole file. JSON previews read every record to return an exact `total_rows`.

## Library directory example

The sample is a CP949-encoded directory of three libraries. In your MCP client, use the absolute path of the downloaded file in place of `/data/library.csv`. [Sample CSV](examples/library.csv)

Call `search_csv` to find the first library whose name contains `분관`.

```json
{"file_path":"/data/library.csv","query":"분관","column":"도서관명","limit":1}
```

Result

```json
{
  "columns": ["도서관코드", "도서관명", "권역", "개관시간", "비고"],
  "matches": [
    {"row_number": 1, "values": ["0017", "가람도서관 별빛분관", "북부", "09:00", "일반, 아동 열람실"]}
  ],
  "truncated": true
}
```

To preview the last library, call `preview_csv` with the following arguments.

```json
{"file_path":"/data/library.csv","offset":2,"limit":1}
```

```markdown
| 도서관코드 | 도서관명 | 권역 | 개관시간 | 비고 |
| --- | --- | --- | --- | --- |
| 0103 | 온새미작은도서관 | 동부 | 09:30 | 자료실 A동 |
```

## Development

From the repository root, run

```sh
cd projects/kdata-csv-mcp
uv sync
uv run pytest
uv build
```

## License

Copyright © 2026 nike1985. [MIT License](LICENSE)
