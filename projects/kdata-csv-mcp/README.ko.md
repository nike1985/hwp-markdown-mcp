# kdata-csv-mcp

[English documentation](README.md)

로컬 MCP 클라이언트에서 한국어 CSV와 TSV 파일을 읽습니다. 데이터를 가져오기 전에 열과 행 수를 확인하고, 필요한 행만 Markdown으로 보거나 특정 문구가 들어간 행을 찾을 수 있습니다. `0017` 같은 도서관 코드의 앞자리 0을 보존합니다.

## 실행 및 Claude Code 연동

uv를 설치한 뒤 다음 명령으로 GitHub v0.1.2 릴리스 휠을 실행합니다. 서버는 표준 입력과 출력으로 MCP 메시지를 주고받습니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/kdata-csv-mcp-v0.1.2/kdata_csv_mcp-0.1.2-py3-none-any.whl kdata-csv-mcp
```

Claude Code가 서버를 자동으로 시작하도록 등록하려면 아래 명령을 사용하세요.

```sh
claude mcp add --transport stdio kdata-csv-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/kdata-csv-mcp-v0.1.2/kdata_csv_mcp-0.1.2-py3-none-any.whl kdata-csv-mcp
```

## Claude Desktop 연동

**설정 → 개발자 → 구성 편집**에서 `claude_desktop_config.json`의 `mcpServers`에 아래 서버 항목을 추가하세요. 파일을 저장한 뒤 Claude Desktop을 다시 시작합니다.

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

## 도구

| 도구 | 반환값 |
| --- | --- |
| `inspect_csv` | 열 이름, 감지한 인코딩과 구분자, 데이터 행 수, 머리글과 열 개수가 다른 행 수를 반환합니다. |
| `preview_csv` | 기본값은 Markdown 표입니다. `format="json"`이면 `columns`, `rows`, `offset`, `total_rows`를 담은 JSON 문자열을 반환합니다. `offset`은 머리글 다음 첫 데이터 행부터 0으로 셉니다. |
| `search_csv` | 지정한 문자열을 포함한 행과 1부터 세는 데이터 행 번호를 반환합니다. 전체 열에서 찾거나 고유한 열 이름을 정확하게 지정할 수 있습니다. `truncated`가 참이면 일치하는 행이 더 있습니다. |

세 도구 모두 `file_path`를 받습니다. UTF-8, CP949(EUC-KR 포함), BOM이 있는 UTF-16을 자동 감지합니다. `encoding` 또는 `delimiter`로 인코딩과 구분자를 직접 지정할 수 있습니다(예: `"cp949"`, `"tab"`). 미리보기와 검색의 `limit`은 1부터 1,000까지입니다.

Markdown 미리보기는 요청한 페이지까지만 레코드를 파싱합니다. BOM이 없어도 파일 앞부분의 UTF-8 바이트를 CP949로 해석할 수 없으면 인코딩 판별을 일찍 마칩니다. 두 인코딩이 모두 가능하면 판별을 위해 파일 끝까지 읽을 수 있습니다. 뒤쪽 레코드에 잘못된 바이트가 있어도 앞 페이지는 표시될 수 있습니다. 파일 전체를 점검하려면 `inspect_csv`를 사용하세요. JSON 미리보기는 정확한 `total_rows`를 구하기 위해 전체 레코드를 읽습니다.

## 도서관 목록 예제

예제는 세 도서관의 정보를 담은 CP949 파일입니다. MCP 클라이언트에서는 `/data/library.csv`를 내려받은 파일의 절대 경로로 바꿔 주세요. [예제 CSV](examples/library.csv)

`search_csv`로 도서관 이름에 `분관`이 들어간 첫 번째 행을 찾습니다.

```json
{"file_path":"/data/library.csv","query":"분관","column":"도서관명","limit":1}
```

반환값

```json
{
  "columns": ["도서관코드", "도서관명", "권역", "개관시간", "비고"],
  "matches": [
    {"row_number": 1, "values": ["0017", "가람도서관 별빛분관", "북부", "09:00", "일반, 아동 열람실"]}
  ],
  "truncated": true
}
```

마지막 도서관 한 곳을 미리 보려면 다음 인수로 `preview_csv`를 호출합니다.

```json
{"file_path":"/data/library.csv","offset":2,"limit":1}
```

```markdown
| 도서관코드 | 도서관명 | 권역 | 개관시간 | 비고 |
| --- | --- | --- | --- | --- |
| 0103 | 온새미작은도서관 | 동부 | 09:30 | 자료실 A동 |
```

## 개발

저장소 루트에서 다음 명령을 실행합니다.

```sh
cd projects/kdata-csv-mcp
uv sync
uv run pytest
uv build
```

## 라이선스

Copyright © 2026 nike1985. [MIT 라이선스](LICENSE)
