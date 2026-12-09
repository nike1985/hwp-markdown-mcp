import json
from pathlib import Path

import pytest

from sami_transcript_mcp.server import inspect_subtitles, read_transcript, search_subtitles


WORKSHOP = Path(__file__).resolve().parents[1] / "examples" / "workshop.smi"
KOREAN_CUES = [
    {"start_ms": 1000, "end_ms": 2000, "text": "오늘은 소리를 기록합니다."},
    {"start_ms": 2000, "end_ms": 3000, "text": "마이크를 켜고\n녹음을 시작하세요."},
    {"start_ms": 4500, "end_ms": None, "text": "녹음 파일을 저장하세요."},
]


def test_inspect_cp949_bilingual_example() -> None:
    info = inspect_subtitles(str(WORKSHOP))
    assert info["format"] == "SAMI"
    assert info["encoding"] == "cp949"
    assert info["tracks"] == ["KRCC", "ENCC"]
    assert info["cue_count"] == 6
    assert info["cue_counts"] == {"KRCC": 3, "ENCC": 3}


def test_read_default_track_preserves_lines_and_unknown_end() -> None:
    result = json.loads(read_transcript(str(WORKSHOP), format="json"))
    assert result == {"track": "KRCC", "cues": KOREAN_CUES, "truncated": False}
    markdown = read_transcript(str(WORKSHOP), track="encc")
    assert "Today we record sound." in markdown
    assert "Save the recording." in markdown
    assert "녹음 파일" not in markdown


@pytest.mark.parametrize(
    ("start", "end", "indices"),
    [
        (0, 1000, []),
        (1500, 2000, [0]),
        (2000, 3000, [1]),
        (3000, 4500, []),
        (5000, None, [2]),
    ],
)
def test_window_selects_overlapping_cues(start: int, end: int | None, indices: list[int]) -> None:
    result = json.loads(read_transcript(str(WORKSHOP), start_ms=start, end_ms=end, format="json"))
    assert result["cues"] == [KOREAN_CUES[i] for i in indices]
    assert result["truncated"] is False


def test_transcript_limit_applies_after_window() -> None:
    result = json.loads(read_transcript(str(WORKSHOP), start_ms=2000, format="json", limit=1))
    assert result["cues"] == KOREAN_CUES[1:2]
    assert result["truncated"] is True


def test_search_is_case_insensitive_and_reports_omitted_matches() -> None:
    assert search_subtitles(str(WORKSHOP), "녹음", track="KRCC", limit=2) == {
        "track": "KRCC", "matches": KOREAN_CUES[1:], "truncated": False,
    }
    result = search_subtitles(str(WORKSHOP), "REcOrD", track="ENCC", limit=1)
    assert result == {
        "track": "ENCC",
        "matches": [{"start_ms": 1000, "end_ms": 2000, "text": "Today we record sound."}],
        "truncated": True,
    }
    assert search_subtitles(str(WORKSHOP), "녹음", track="ENCC")["matches"] == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"track": "missing"}, {"format": "yaml"}, {"start_ms": -1},
        {"start_ms": 3000, "end_ms": 2500}, {"limit": 0},
    ],
)
def test_invalid_transcript_options(arguments: dict) -> None:
    with pytest.raises(ValueError):
        read_transcript(str(WORKSHOP), **arguments)


def test_empty_query() -> None:
    with pytest.raises(ValueError):
        search_subtitles(str(WORKSHOP), "  ")


@pytest.mark.parametrize("codec", ["utf-8-sig", "utf-16"])
def test_srt_preserves_explicit_end_and_multiline_text(tmp_path: Path, codec: str) -> None:
    path = tmp_path / "회의.srt"
    source = (
        "1\r\n00:00:01,250 --> 00:00:02,900\r\n창문을 엽니다.\r\n잠시 기다리세요.\r\n\r\n"
        "2\r\n00:00:05,000 --> 00:00:06,000\r\n준비됐습니다.\r\n"
    )
    path.write_bytes(source.encode(codec))
    info = inspect_subtitles(str(path))
    assert (info["format"], info["encoding"], info["cue_count"]) == ("SRT", codec, 2)
    result = json.loads(read_transcript(str(path), format="json"))
    assert result["cues"] == [
        {"start_ms": 1250, "end_ms": 2900, "text": "창문을 엽니다.\n잠시 기다리세요."},
        {"start_ms": 5000, "end_ms": 6000, "text": "준비됐습니다."},
    ]
    assert search_subtitles(str(path), "준비")["matches"] == result["cues"][1:]


def test_clear_only_affects_its_own_track(tmp_path: Path) -> None:
    path = tmp_path / "partial-clear.sami"
    path.write_text(
        "<SAMI><BODY><SYNC Start=0><P Class=KRCC>안녕<P Class=ENCC>Hello"
        "<SYNC Start=1000><P Class=ENCC>&nbsp;"
        "<SYNC Start=2000><P Class=KRCC>다시 안녕</BODY></SAMI>",
        encoding="utf-8",
    )
    korean = json.loads(read_transcript(str(path), track="KRCC", format="json"))
    assert korean["cues"] == [
        {"start_ms": 0, "end_ms": 2000, "text": "안녕"},
        {"start_ms": 2000, "end_ms": None, "text": "다시 안녕"},
    ]
    english = json.loads(read_transcript(str(path), track="ENCC", format="json"))
    assert english["cues"] == [{"start_ms": 0, "end_ms": 1000, "text": "Hello"}]


def test_inline_sami_languages_and_multiline_clear(tmp_path: Path) -> None:
    path = tmp_path / "언어.smi"
    path.write_text(
        "<SAMI><BODY><SYNC Start=500><P lang=ko-KR>녹음 시작"
        "<P lang=ko-KR>&nbsp;<SYNC Start=650><P lang=en-GB>Recording"
        "<SYNC Start=880><P lang=en-GB>&nbsp;<SYNC Start=1250><P lang=ko-KR>&nbsp;"
        "</BODY></SAMI>", encoding="utf-8",
    )
    assert inspect_subtitles(str(path))["cue_counts"] == {"ko-KR": 1, "en-GB": 1}
    for track, start, end, text in [
        ("ko-KR", 500, 1250, "녹음 시작"), ("en-GB", 650, 880, "Recording"),
    ]:
        output = json.loads(read_transcript(str(path), track=track, format="json"))
        assert output["cues"] == [{"start_ms": start, "end_ms": end, "text": text}]


def test_srt_literal_sound_labels_and_formatting(tmp_path: Path) -> None:
    path = tmp_path / "음향.srt"
    path.write_text(
        "1\n00:00:02 --> 00:00:05,125\n<DOOR OPENS>\n\n"
        "2\n00:00:05.5 --> 00:00:08\n"
        '<font color="red"><B>문</B></font><br />&lt;i&gt; &amp; <I KNOW!>\n',
        encoding="utf-8",
    )
    result = json.loads(read_transcript(str(path), format="json"))
    assert result["cues"] == [
        {"start_ms": 2000, "end_ms": 5125, "text": "<DOOR OPENS>"},
        {"start_ms": 5500, "end_ms": 8000, "text": "문\n<i> & <I KNOW!>"},
    ]


@pytest.mark.parametrize("timing", [
    "00:00:07 --> 00:00:06", "00:60:00 --> 01:01:00", "00:00:02, --> 00:00:03",
])
def test_invalid_srt_intervals_raise(tmp_path: Path, timing: str) -> None:
    path = tmp_path / "invalid.srt"
    path.write_text(f"1\n{timing}\n본문", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid SRT"):
        inspect_subtitles(str(path))


@pytest.mark.parametrize("suffix", [".smi", ".srt", ".txt"])
def test_unreadable_subtitle_file_has_an_error(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"broken{suffix}"
    path.write_bytes(b"This file contains no timestamped captions.")
    with pytest.raises(ValueError):
        inspect_subtitles(str(path))
