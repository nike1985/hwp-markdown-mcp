import json
from pathlib import Path

import pytest

from sami_transcript_mcp.server import read_transcript


def read_cues(path: Path, text: str) -> list[dict]:
    path.write_text(text, encoding="utf-8")
    return json.loads(read_transcript(str(path), format="json"))["cues"]


def test_adjacent_cues_accept_mixed_numbering_and_keep_time_order(tmp_path):
    cues = read_cues(
        tmp_path / "adjacent.srt",
        "7\n00:00:05,000 --> 00:00:06,000\n포장\n"
        "9\n00:00:01,000 --> 00:00:03,000\n<i>준비</i>\n"
        "00:00:04,000 --> 00:00:05,000\n확인\n",
    )
    assert cues == [
        {"start_ms": 1000, "end_ms": 3000, "text": "준비"},
        {"start_ms": 4000, "end_ms": 5000, "text": "확인"},
        {"start_ms": 5000, "end_ms": 6000, "text": "포장"},
    ]


def test_internal_blank_lines_and_arrow_dialogue(tmp_path):
    cues = read_cues(
        tmp_path / "dialogue.srt",
        "1\n00:00:01 --> 00:00:02\n먼저\n \t\n10:30 --> 11:00\n00:00:12 --> 녹음 시작\n수신 --> 송신\n\n"
        "2\n00:00:03 --> 00:00:04\n다음\n",
    )
    assert [cue["text"] for cue in cues] == ["먼저\n\n10:30 --> 11:00\n00:00:12 --> 녹음 시작\n수신 --> 송신", "다음"]


def test_numeric_dialogue_before_indexed_and_unindexed_cues(tmp_path):
    cues = read_cues(
        tmp_path / "numbers.srt",
        "1\n00:00:01 --> 00:00:02\n42\n\n"
        "2\n00:00:03 --> 00:00:04\n1999\n43\n\n"
        "00:00:05 --> 00:00:06\n12\n",
    )
    assert [cue["text"] for cue in cues] == ["42", "1999\n43", "12"]


def test_blank_lines_between_index_and_timing(tmp_path):
    cues = read_cues(
        tmp_path / "spaced.srt",
        "\n0\n\n00:00:01 --> 00:00:02\n\n첫 문장\n\n \n\n"
        "1\n\n\n00:00:03 --> 00:00:04\n\n둘째 문장\n",
    )
    assert [cue["text"] for cue in cues] == ["첫 문장", "둘째 문장"]


def test_punctuation_after_end_timestamp(tmp_path):
    cues = read_cues(
        tmp_path / "period.srt", "3\n00:00:05,250 --> 00:00:08,125.\n준비 완료",
    )
    assert cues == [{"start_ms": 5250, "end_ms": 8125, "text": "준비 완료"}]


@pytest.mark.parametrize("timing", ["00:99:10 --> 01:00:20", "00:00:12 --> missing end"])
def test_malformed_timing_after_a_valid_cue(tmp_path, timing):
    with pytest.raises(ValueError, match="Invalid SRT timing"):
        read_cues(
            tmp_path / "broken.srt",
            f"00:00:01 --> 00:00:02\n정상\n\n2\n{timing}\n오류",
        )
