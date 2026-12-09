# pptx-notes-mcp

[English documentation](README.md)

Claude 등 MCP 클라이언트에서 로컬 PowerPoint 프레젠테이션(`.pptx`)의 발표자 노트를 읽습니다. 발표 때 언급할 문구가 어느 슬라이드에 있는지 찾거나, 리허설에 필요한 구간만 골라 노트를 읽을 수 있습니다.

## 실행 및 Claude Code 연동

uv를 설치한 뒤 다음 명령으로 GitHub v0.1.2 릴리스 휠을 실행합니다. 서버는 표준 입력과 출력으로 MCP 메시지를 주고받습니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/pptx-notes-mcp-v0.1.2/pptx_notes_mcp-0.1.2-py3-none-any.whl pptx-notes-mcp
```

Claude Code가 서버를 자동으로 시작하도록 등록하려면 아래 명령을 사용하세요.

```sh
claude mcp add --transport stdio pptx-notes-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/pptx-notes-mcp-v0.1.2/pptx_notes_mcp-0.1.2-py3-none-any.whl pptx-notes-mcp
```

## Claude Desktop 연동

**설정 → 개발자 → 구성 편집**에서 `claude_desktop_config.json`의 `mcpServers`에 아래 서버 항목을 추가하세요. 파일을 저장한 뒤 Claude Desktop을 다시 시작합니다.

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

## 도구

| 도구 | 반환값 |
| --- | --- |
| `inspect_presentation` | 프레젠테이션 제목, 전체 슬라이드 수, 발표자 노트가 작성된 슬라이드 수, 숨김 슬라이드 수를 반환합니다. |
| `read_slide_notes` | 지정한 범위를 발표 순서대로 읽어 Markdown 또는 `slides`와 `truncated`를 담은 JSON 문자열로 반환합니다. |
| `search_slide_notes` | 발표자 노트에서 대소문자를 구분하지 않고 `query`를 찾아 해당 슬라이드의 제목과 노트 전문을 반환합니다. `truncated`가 참이면 일치하는 슬라이드가 더 있습니다. |

세 도구 모두 `file_path`를 받습니다. 일반 PowerPoint 파일과 **Strict Open XML 프레젠테이션** 형식으로 저장한 파일(`.pptx`)을 읽습니다. 원본 파일은 최대 64 MiB, 압축 해제 후에는 최대 256 MiB까지 처리합니다. 노트에는 발표자 노트 본문만 담고, 슬라이드 제목은 별도 항목으로 제공합니다. 슬라이드 화면의 글과 노트 페이지의 바닥글은 검색에서 제외합니다.

검색할 때는 영문 대소문자를 구분하지 않으며, 한글이 자모로 분리되어 저장된 경우에도 `질문`처럼 완성된 글자로 찾을 수 있습니다. 발표 대본의 들여쓰기, 탭, 빈 줄을 그대로 복사하려면 JSON 형식을 사용하세요. 공백 문자만 있는 노트는 빈 문자열로 반환합니다.

`read_slide_notes`의 `start_slide`와 `end_slide`는 1부터 세며 양 끝 슬라이드를 모두 포함합니다. 노트가 비어 있는 슬라이드도 읽기 결과에 포함됩니다. 읽기와 검색 모두 기본값으로 숨김 슬라이드를 포함합니다. `include_hidden`을 `false`로 설정하면 숨김 슬라이드를 건너뛰고 원본 슬라이드 번호를 유지합니다.

## 발표자 노트 예제

예제 프레젠테이션을 내려받고 MCP 클라이언트에서 `/data/briefing.pptx`를 파일의 절대 경로로 바꿔 주세요. [예제 프레젠테이션](examples/briefing.pptx)

예제에는 슬라이드 세 장이 있습니다. 2번은 숨김 슬라이드이고, 3번은 발표자 노트가 비어 있습니다. 발표에 표시되는 슬라이드에서 ‘질문’을 언급한 대목을 찾으려면 다음 인수로 `search_slide_notes`를 호출하세요.

```json
{"file_path":"/data/briefing.pptx","query":"질문","include_hidden":false}
```

반환값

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

2~3번 슬라이드 중 발표에 표시되는 노트를 읽으려면 아래 인수로 `read_slide_notes`를 호출하세요. Markdown 결과에는 원본 번호인 3번이 표시됩니다.

```json
{"file_path":"/data/briefing.pptx","start_slide":2,"end_slide":3,"include_hidden":false}
```

```markdown
## Slide 3 — 마무리

*No speaker notes.*
```

## 개발

저장소 루트에서 다음 명령을 실행합니다.

```sh
cd projects/pptx-notes-mcp
uv sync
uv run pytest
uv build
```

## 라이선스

Copyright © 2026 nike1985. [MIT 라이선스](LICENSE)
