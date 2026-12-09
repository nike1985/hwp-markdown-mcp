import json
from pathlib import Path
from unicodedata import normalize

import pytest
from pptx import Presentation

from make_briefing import make_briefing
from pptx_notes_mcp.server import inspect_presentation, read_slide_notes, search_slide_notes


SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "briefing.pptx"
FIRST = {
    "slide_number": 1,
    "title": "첫 모임",
    "notes": "오늘의 목표를 한 문장으로 소개합니다.\n참가자에게 가장 궁금한 질문을 하나 받습니다.",
    "hidden": False,
}
SECOND = {
    "slide_number": 2,
    "title": "실습",
    "notes": "예제의 첫 행을 함께 읽습니다.\n질문이 나오면 표의 열 이름을 다시 짚습니다.",
    "hidden": True,
}
THIRD = {"slide_number": 3, "title": "마무리", "notes": "", "hidden": False}


def test_inspect_and_read_public_example():
    assert inspect_presentation(str(SAMPLE)) == {
        "title": "작은 도서관 자료 읽기",
        "slide_count": 3,
        "noted_slide_count": 2,
        "hidden_slide_count": 1,
    }
    assert json.loads(read_slide_notes(str(SAMPLE), format="json")) == {
        "slides": [FIRST, SECOND, THIRD], "truncated": False,
    }
    markdown = read_slide_notes(str(SAMPLE))
    assert markdown.index("첫 모임") < markdown.index("실습") < markdown.index("마무리")
    assert "오늘의 목표를 한 문장으로 소개합니다." in markdown
    assert "배포용 꼬리말" not in markdown


def test_hidden_filter_and_inclusive_range():
    page = json.loads(read_slide_notes(str(SAMPLE), start_slide=2, end_slide=3, format="json"))
    assert page == {"slides": [SECOND, THIRD], "truncated": False}
    page = json.loads(read_slide_notes(str(SAMPLE), include_hidden=False, limit=2, format="json"))
    assert page == {"slides": [FIRST, THIRD], "truncated": False}
    page = json.loads(read_slide_notes(str(SAMPLE), include_hidden=False, limit=1, format="json"))
    assert page == {"slides": [FIRST], "truncated": True}


def test_search_only_speaker_notes():
    assert search_slide_notes(str(SAMPLE), "질문") == {"matches": [FIRST, SECOND], "truncated": False}
    assert search_slide_notes(str(SAMPLE), "질문", limit=1) == {"matches": [FIRST], "truncated": True}
    assert search_slide_notes(str(SAMPLE), "질문", include_hidden=False, limit=1) == {
        "matches": [FIRST], "truncated": False,
    }
    # The visible body, slide title and printable notes-page footer are all separate.
    for query in ("좌석 수", "마무리", "배포용 꼬리말"):
        assert search_slide_notes(str(SAMPLE), query) == {"matches": [], "truncated": False}


@pytest.mark.parametrize(("stored", "typed"), [("NFD", "NFC"), ("NFC", "NFD")])
def test_search_matches_canonical_unicode_and_preserves_original_notes(tmp_path, stored, typed):
    path = tmp_path / "다국어.pptx"
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    notes = normalize(stored, "질문 · Café · Straße · ①")
    slide.notes_slide.notes_text_frame.text = notes
    deck.save(path)
    expected = {"slide_number": 1, "title": "", "notes": notes, "hidden": False}
    for phrase in ("질문", "CAFÉ", "STRASSE"):
        result = search_slide_notes(str(path), normalize(typed, phrase))
        assert result == {"matches": [expected], "truncated": False}
    for distinct in ("CAFE", "1"):
        assert search_slide_notes(str(path), distinct)["matches"] == []


def test_reordered_slides_follow_presentation_order(tmp_path):
    path = tmp_path / "순서 변경.pptx"
    make_briefing(path)
    deck = Presentation(path)
    # Move slide3.xml to the front in presentation.xml, keeping the part's name.
    ids = deck.slides._sldIdLst
    ids.insert(0, ids[-1])
    deck.save(path)
    slides = json.loads(read_slide_notes(str(path), format="json"))["slides"]
    assert slides == [
        {**THIRD, "slide_number": 1},
        {**FIRST, "slide_number": 2},
        {**SECOND, "slide_number": 3},
    ]
    assert search_slide_notes(str(path), "질문")["matches"] == slides[1:]


def test_explicit_blank_notes_page(tmp_path):
    path = tmp_path / "빈 노트.pptx"
    deck = Presentation(SAMPLE)
    deck.slides[2].notes_slide.notes_text_frame.text = " \n\t"
    deck.save(path)
    assert inspect_presentation(str(path))["noted_slide_count"] == 2
    page = json.loads(read_slide_notes(str(path), start_slide=3, format="json"))
    assert page == {"slides": [THIRD], "truncated": False}


def test_nonempty_notes_keep_authored_indentation_and_line_breaks(tmp_path):
    path = tmp_path / "진행 대본.pptx"
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    frame = slide.notes_slide.notes_text_frame
    paragraph = frame.paragraphs[0]
    paragraph.add_run().text = "\n  진행자: 읽어 주세요.\n  해설자: 네."
    paragraph.add_line_break()
    paragraph.add_run().text = "  다음 순서\t "
    frame.add_paragraph()
    deck.save(path)

    text = "\n  진행자: 읽어 주세요.\n  해설자: 네.\n  다음 순서\t \n"
    result = json.loads(read_slide_notes(str(path), format="json"))
    assert result["slides"][0]["notes"] == text
    assert search_slide_notes(str(path), "해설자")["matches"][0]["notes"] == text


@pytest.mark.parametrize(("tool", "options"), [
    (read_slide_notes, {"start_slide": 0}),
    (read_slide_notes, {"start_slide": 2, "end_slide": 1}),
    (read_slide_notes, {"format": "html"}),
    (read_slide_notes, {"limit": 0}),
    (search_slide_notes, {"query": ""}),
    (search_slide_notes, {"query": "질문", "limit": -1}),
])
def test_invalid_request(tool, options):
    with pytest.raises(ValueError):
        tool(str(SAMPLE), **options)


def test_corrupt_presentation(tmp_path):
    path = tmp_path / "손상됨.pptx"
    path.write_bytes(SAMPLE.read_bytes()[:300])
    with pytest.raises(ValueError):
        inspect_presentation(str(path))
