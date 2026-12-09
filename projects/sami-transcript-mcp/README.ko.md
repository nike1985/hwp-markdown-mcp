# sami-transcript-mcp

[English documentation](README.md)

로컬 MCP 클라이언트에서 SAMI(`.smi`, `.sami`) 및 SubRip(`.srt`) 자막을 읽고 검색합니다. 언어 트랙이나 시간 범위를 지정하면 필요한 자막과 원래의 재생 시각을 함께 확인할 수 있습니다.

## 실행 및 Claude Code 연동

uv를 설치한 뒤 다음 명령으로 GitHub v0.1.1 릴리스 휠을 실행합니다. 서버는 표준 입력과 출력으로 MCP 메시지를 주고받습니다. [uv 설치 안내](https://docs.astral.sh/uv/getting-started/installation/)

```sh
uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl sami-transcript-mcp
```

Claude Code가 서버를 자동으로 시작하도록 등록하려면 아래 명령을 사용하세요.

```sh
claude mcp add --transport stdio sami-transcript-mcp -- uvx --from https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl sami-transcript-mcp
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
        "https://github.com/nike1985/hwp-markdown-mcp/releases/download/sami-transcript-mcp-v0.1.1/sami_transcript_mcp-0.1.1-py3-none-any.whl",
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

SAMI는 문단의 `class`, `lang`, `id` 순으로 트랙 이름을 찾습니다. 트랙별로 표시 시간을 계산하므로 영어 자막만 지우는 시점에도 한국어 자막은 다음 한국어 자막 변경 시점까지 유지됩니다.

SRT는 정수 초 단위 시각과 쉼표 또는 마침표로 소수점을 표기한 시각을 읽습니다. `<DOOR OPENS>`처럼 꺾쇠로 둘러싼 소리 설명과 줄바꿈은 보존하고, `<i>`와 `<font>` 등의 서식 태그는 제거합니다.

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
