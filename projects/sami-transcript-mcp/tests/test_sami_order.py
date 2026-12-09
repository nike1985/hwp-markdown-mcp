import json

import pytest

from sami_transcript_mcp.server import inspect_subtitles, read_transcript


def test_grouped_language_tracks_have_independent_timelines(tmp_path):
    path = tmp_path / "grouped.smi"
    path.write_text(
        "<SAMI><BODY>"
        "<SYNC Start=1000><P Class=KRCC>시작"
        "<SYNC Start=2000><P Class=krcc>다음"
        "<SYNC Start=3000><P Class=KRCC>&nbsp;"
        "<SYNC Start=4000><P Class=KRCC>끝"
        "<SYNC Start=500><P Class=ENCC>Start"
        "<SYNC Start=1500><P Class=ENCC>&nbsp;"
        "<SYNC Start=2500><P Class=ENCC>Finish"
        "</BODY></SAMI>", encoding="utf-8",
    )
    assert inspect_subtitles(str(path))["tracks"] == ["KRCC", "ENCC"]
    assert json.loads(read_transcript(str(path), format="json"))["cues"] == [
        {"start_ms": 1000, "end_ms": 2000, "text": "시작"},
        {"start_ms": 2000, "end_ms": 3000, "text": "다음"},
        {"start_ms": 4000, "end_ms": None, "text": "끝"},
    ]
    assert json.loads(read_transcript(str(path), track="encc", format="json"))["cues"] == [
        {"start_ms": 500, "end_ms": 1500, "text": "Start"},
        {"start_ms": 2500, "end_ms": None, "text": "Finish"},
    ]


@pytest.mark.parametrize("first,second", [
    ("앞", "뒤"), ("앞", "&nbsp;"), ("&nbsp;", "뒤"), ("&nbsp;", "&nbsp;"),
])
def test_same_track_time_cannot_go_backwards_even_across_clears(tmp_path, first, second):
    path = tmp_path / "backwards.smi"
    path.write_text(
        f"<SAMI><BODY><SYNC Start=200><P Class=KRCC>{first}"
        "<SYNC Start=20><P Class=ENCC>First English cue"
        f"<SYNC Start=150><P Class=krcc>{second}</BODY></SAMI>",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="reading order within track 'KRCC'"):
        inspect_subtitles(str(path))


def test_bare_nbsp_clips_grouped_tracks_by_time(tmp_path):
    path = tmp_path / "grouped-clears.smi"
    path.write_text(
        "<SAMI><BODY>"
        "<SYNC Start=10><P Class=KRCC>첫 장"
        "<SYNC Start=100><P Class=KRCC>둘째 장"
        "<SYNC Start=400><P Class=KRCC>셋째 장"
        "<SYNC Start=800>&nbsp;"
        "<SYNC Start=200>&#160;"
        "<SYNC Start=0><P Class=ENCC>Opening"
        "<SYNC Start=50><P Class=ENCC>&nbsp;"
        "<SYNC Start=200><P Class=ENCC>At the clear"
        "<SYNC Start=900><P Class=ENCC>After both clears"
        "</BODY></SAMI>", encoding="utf-8",
    )
    for track, expected in [
        ("KRCC", [(10, 100), (100, 200), (400, 800)]),
        ("ENCC", [(0, 50), (200, 800), (900, None)]),
    ]:
        cues = json.loads(read_transcript(str(path), track=track, format="json"))["cues"]
        assert [(cue["start_ms"], cue["end_ms"]) for cue in cues] == expected


def test_only_unattributed_nbsp_without_caption_text_clears_other_tracks(tmp_path):
    path = tmp_path / "scoped-clears.smi"
    path.write_text(
        "<SAMI><BODY><SYNC Start=0><P Class=KRCC>계속"
        "<SYNC Start=100>\n\t "
        "<SYNC Start=200>&nbsp;<P Class=ENCC>Still speaking"
        "<SYNC Start=300>&nbsp;<P Class=ENCC>&nbsp;"
        "<SYNC Start=400><P>&nbsp;"
        "<SYNC Start=500>&nbsp;\n</BODY></SAMI>", encoding="utf-8",
    )
    assert inspect_subtitles(str(path))["tracks"] == ["KRCC", "ENCC"]
    for track, start, end in [("KRCC", 0, 500), ("ENCC", 200, 300)]:
        cues = json.loads(read_transcript(str(path), track=track, format="json"))["cues"]
        assert [(cue["start_ms"], cue["end_ms"]) for cue in cues] == [(start, end)]
