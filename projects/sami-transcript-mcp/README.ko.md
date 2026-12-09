# sami-transcript-mcp

[English documentation](README.md)

로컬 MCP 클라이언트에서 SAMI(`.smi`, `.sami`) 및 SubRip(`.srt`) 자막을 읽고 검색합니다. 언어 트랙이나 시간 범위를 지정하면 필요한 자막과 원래의 재생 시각을 함께 확인할 수 있습니다.

## 실행 및 Claude Code 연동

uv를 설치한 뒤 다음 명령으로 GitHub v0.1.2 릴리스 휠을 실행합니다. 서버는 표준 입력과 출력으로 MCP 메시지를 주고받습니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.2/sami_transcript_mcp-0.1.2-py3-none-any.whl sami-transcript-mcp
```

Claude Code가 서버를 자동으로 시작하도록 등록하려면 아래 명령을 사용하세요.

```sh
claude mcp add --transport stdio sami-transcript-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.2/sami_transcript_mcp-0.1.2-py3-none-any.whl sami-transcript-mcp
```

## Claude Desktop 연동

**설정 → 개발자 → 구성 편집**에서 `claude_desktop_config.json`의 `mcpServers`에 아래 서버 항목을 추가하세요. 파일을 저장한 뒤 Claude Desktop을 다시 시작합니다.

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

## 도구

| 도구 | 반환값 |
| --- | --- |
| `inspect_subtitles` | 자막 형식, 인코딩, 트랙 이름, 전체 자막 수와 트랙별 자막 수를 반환합니다. |
| `read_transcript` | 시각을 표시한 Markdown이나 `track`, `cues`, `truncated`를 담은 JSON 문자열을 반환합니다. `start_ms`와 `end_ms`로 시간 범위를 지정하면 해당 구간과 겹치는 자막을 가져옵니다. |
| `search_subtitles` | 선택한 트랙에서 검색어를 포함한 자막과 밀리초 단위의 시작·종료 시각을 반환합니다. `truncated`가 참이면 일치하는 자막이 더 있습니다. |

세 도구 모두 `file_path`를 받으며 자막 파일당 최대 32 MiB까지 처리합니다. 읽기와 검색에서 `track`을 생략하면 자막 내용이 있는 첫 번째 트랙을 선택합니다. SRT의 트랙 이름은 `default`입니다. 종료 시각을 알 수 없는 SAMI 자막은 JSON에서 `end_ms`가 `null`입니다. UTF-8, BOM이 있는 UTF-16, CP949를 지원합니다.

SAMI는 문단의 `class`, `lang`, `id` 순으로 트랙 이름을 찾습니다. 각 트랙 안에서 시각이 순서대로 나오면 여러 언어를 번갈아 적거나 한 언어를 끝까지 적은 뒤 다음 언어를 시작할 수 있습니다. 빈 자막 문단은 해당 트랙만 지웁니다. 문단 없이 `&nbsp;`만 들어 있는 `SYNC`는 그전에 표시되던 모든 트랙의 자막을 지웁니다. 같은 시각에 시작하는 새 자막은 표시합니다.

SRT는 정수 초 단위 시각과 쉼표 또는 마침표로 소수점을 표기한 시각을 읽습니다. 자막 사이에 빈 줄이 없어도 다음 시간 표시 줄에서 새 자막을 시작하며, 대사 안의 빈 줄은 보존합니다. 다음 시간 표시 줄 바로 앞에 정수 하나만 있는 줄은 새 자막의 번호로 읽습니다. `<DOOR OPENS>`처럼 꺾쇠로 둘러싼 소리 설명은 유지하고, `<i>`와 `<font>` 등의 서식 태그는 제거합니다.

## 이중 언어 워크숍 자막 예제

CP949 예제에는 워크숍 자막이 한국어(`KRCC`)와 영어(`ENCC`)로 담겨 있습니다. MCP 클라이언트에서는 `/data/workshop.smi`를 내려받은 파일의 절대 경로로 바꿔 주세요. [예제 SAMI 자막](examples/workshop.smi)

`search_subtitles`로 한국어 트랙에서 `녹음`을 처음 언급한 시각을 찾습니다.

```json
{"file_path":"/data/workshop.smi","query":"녹음","track":"KRCC","limit":1}
```

반환값

```json
{
  "track": "KRCC",
  "matches": [
    {"start_ms": 2000, "end_ms": 3000, "text": "마이크를 켜고\n녹음을 시작하세요."}
  ],
  "truncated": true
}
```

1초부터 2초 사이의 영어 자막을 읽으려면 `read_transcript`를 호출합니다.

```json
{"file_path":"/data/workshop.smi","track":"ENCC","start_ms":1000,"end_ms":2000}
```

```markdown
## ENCC

**00:00:01.000 → 00:00:02.000**  
Today we record sound.
```

## 개발

저장소 루트에서 다음 명령을 실행합니다.

```sh
cd projects/sami-transcript-mcp
uv sync
uv run pytest
uv build
```

## 라이선스

Copyright © 2026 nike1985. [MIT 라이선스](LICENSE)
