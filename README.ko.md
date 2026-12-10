# hwp-markdown-mcp

[English documentation (README.md)](README.md)

`hwp-markdown-mcp`는 Claude를 비롯한 MCP 클라이언트에서 한글 문서를 읽을 수 있게 해 주는 로컬 MCP(Model Context Protocol) 서버입니다. 문서 경로를 지정해 본문을 Markdown으로 변환하거나, 표만 추출하거나, 문서 정보를 조회할 수 있습니다.

## 샘플로 바로 확인하기

1. [데스크톱 확장 파일](https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp-markdown-mcp.mcpb)을 받습니다. Claude Desktop에서 **설정 → 데스크톱 앱 → 확장 관리 → 고급 설정 → 확장 설치**를 열고 내려받은 파일을 선택하세요. 처음 실행하면 uv가 잠금 파일에 지정된 의존성을 내려받습니다. [Claude Desktop 공식 안내](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)
2. [분기 보고서 샘플](https://raw.githubusercontent.com/nike1985/hwp-markdown-mcp/v0.1.1/examples/quarterly-report.hwpx)을 내려받고 Claude에 “`extract_hwp_tables`로 이 파일의 표를 JSON으로 꺼내 줘”라고 요청하세요. 파일의 로컬 절대 경로를 함께 적습니다.
3. `자료 | 원본` 행의 금액이 `120`이고, `비고` 셀에 줄바꿈이 남는지 확인하세요. [기대하는 Markdown 결과](examples/quarterly-report.md)

## 지원 문서

- **HWPX (`.hwpx`)** — Python 표준 라이브러리로 문서 패키지 안의 XML을 읽습니다. 문단, 스타일로 구분할 수 있는 제목과 목록, 표를 문서에 나오는 순서대로 변환합니다.
- **HWP 5 (`.hwp`)** — `olefile`로 OLE 스트림을 읽고 압축 여부에 관계없이 본문 문단과 표를 추출합니다. 암호나 DRM이 적용된 문서 또는 배포용 문서는 보호가 해제된 사본을 사용하세요. OLE 형식을 쓰기 전의 구형 HWP 문서는 한컴오피스에서 HWPX로 다시 저장한 뒤 사용할 수 있습니다.
- **표** — 첫 행을 Markdown 표의 머리글로 사용합니다. 병합된 셀의 텍스트는 왼쪽 위 칸에 한 번만 넣고 나머지 칸은 빈 문자열로 둡니다. 중첩 표는 바깥 셀 안에 한 행씩 표시하며, 표 추출 도구에서는 독립된 표로도 반환합니다. 행과 열을 유지한 채 셀 텍스트를 프로그램에서 처리하려면 JSON 형식을 사용하세요.

HWP 본문은 구역당 최대 64 MiB까지, HWPX는 읽어 들이는 XML의 압축 해제 후 크기를 합쳐 문서당 최대 128 MiB까지 처리합니다. 표 하나의 최대 크기는 병합된 영역을 포함해 100만 칸입니다.

## uv로 실행하기

`uvx`가 포함된 uv를 설치한 뒤 다음 명령을 실행합니다. GitHub의 v0.1.1 릴리스 휠을 내려받아 별도 환경에서 서버를 시작합니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp_markdown_mcp-0.1.1-py3-none-any.whl hwp-markdown-mcp
```

서버는 표준 입력과 출력으로 MCP 메시지를 주고받으며 클라이언트 연결을 기다립니다. 아래와 같이 연동하면 클라이언트가 서버를 자동으로 실행합니다. 로컬 소스에서 실행하려면 프로젝트 폴더에서 다음 명령을 사용하세요.

```sh
uv sync
uv run hwp-markdown-mcp
```

## Claude Desktop 연동

**설정 → 개발자 → 구성 편집**을 엽니다. `claude_desktop_config.json`의 `mcpServers`에 기존 항목을 유지하면서 `hwp-markdown-mcp`를 추가합니다. 파일을 저장한 뒤 Claude Desktop을 완전히 종료하고 다시 실행합니다.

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

Desktop이 `uvx`를 찾지 못하면 `command`에 `uvx` 실행 파일의 절대 경로를 입력하세요.

## Claude Code 연동

Claude Code를 사용할 프로젝트에서 다음 명령으로 서버를 등록하고 연결 상태를 확인합니다.

```sh
claude mcp add --transport stdio hwp-markdown-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/v0.1.1/hwp_markdown_mcp-0.1.1-py3-none-any.whl hwp-markdown-mcp
claude mcp get hwp-markdown-mcp
```

연동한 클라이언트에서 “`/absolute/path/to/report.hwpx`의 표를 JSON으로 추출해 줘”라고 요청해 보세요. 서버를 실행한 환경에서 읽을 수 있는 문서의 절대 경로를 지정합니다.

## 제공 도구

| 도구 | 반환값 |
| --- | --- |
| `convert_hwp_to_markdown(file_path)` | 본문과 그 안의 표를 문서 순서대로 담은 Markdown 문자열입니다. |
| `extract_hwp_tables(file_path, format="markdown")` | 모든 표를 Markdown 문자열로 반환합니다. `format="json"`을 지정하면 JSON 문자열을 반환합니다. 표가 없는 문서는 각각 빈 문자열 또는 `[]`를 반환합니다. |
| `get_hwp_info(file_path)` | `format`(`HWPX` 또는 `HWP`), `size_bytes`(바이트 단위 크기), `paragraph_count`(셀 내부 문단 포함), `table_count`(표 개수), `metadata`를 담은 객체입니다. 문서에서 읽을 수 있는 경우 `metadata`에 `title`, `author` 등이 포함됩니다. |

아래는 두 열짜리 표가 하나 있는 문서의 JSON 반환 예시입니다. 배열은 바깥에서부터 표, 행, 셀 순서로 구성됩니다.

```json
[[["항목", "수량"], ["연필", "3"]]]
```

## 함께 쓸 수 있는 도구

이 저장소에서 별도로 설치할 수 있는 로컬 MCP 서버도 제공합니다.

- [kdata-csv-mcp](projects/kdata-csv-mcp/README.ko.md)는 CP949를 비롯한 한국어 CSV·TSV를 읽고, 코드 앞자리의 0을 유지하며 행을 조회하거나 검색합니다.
- [sami-transcript-mcp](projects/sami-transcript-mcp/README.ko.md)는 한국어 SMI·SRT 자막에서 언어 트랙과 시간 구간을 선택하거나 대사를 검색합니다.
- [pptx-notes-mcp](projects/pptx-notes-mcp/README.ko.md)는 PowerPoint 발표자 노트를 원래 슬라이드 번호와 함께 읽고 검색합니다.

## 개발

```sh
uv sync
uv run pytest
uv build
```

테스트용 문서는 테스트 실행 중에 생성합니다. 기여 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)에 정리되어 있습니다.

## 라이선스

Copyright © 2026 nike1985. [MIT 라이선스](LICENSE)
