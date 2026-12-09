"""Regenerate the original public example with `python tests/make_briefing.py`."""

from datetime import datetime
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.util import Inches, Pt


def make_briefing(path: Path) -> None:
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    props = deck.core_properties
    props.title = "작은 도서관 자료 읽기"
    props.subject = "도서관 자료를 활용한 독서 모임"
    props.author = props.last_modified_by = "pptx-notes-mcp"
    props.comments = "Original fictional training example distributed under the MIT License."
    props.created = props.modified = datetime(2026, 1, 1)

    pages = [
        ("첫 모임", "자료에서 함께 확인할 질문을 고릅니다.",
         "오늘의 목표를 한 문장으로 소개합니다.\n참가자에게 가장 궁금한 질문을 하나 받습니다."),
        ("실습", "도서관 표에서 개관 시간과 좌석 수를 찾습니다.",
         "예제의 첫 행을 함께 읽습니다.\n질문이 나오면 표의 열 이름을 다시 짚습니다."),
        ("마무리", "각자 다음에 더 알아보고 싶은 내용을 나눕니다.", None),
    ]
    for title, body, notes in pages:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = RGBColor.from_string("EEF4F1")
        heading = slide.shapes.title
        heading.left, heading.top = Inches(1), Inches(1.7)
        heading.width, heading.height = Inches(11), Inches(1.1)
        heading.text = title
        title_font = heading.text_frame.paragraphs[0].runs[0].font
        title_font.size = Pt(54)
        title_font.color.rgb = RGBColor.from_string("15483F")
        content = slide.placeholders[1]
        content.left, content.top = Inches(1), Inches(3.2)
        content.width, content.height = Inches(11), Inches(2)
        content.text = body
        body_font = content.text_frame.paragraphs[0].runs[0].font
        body_font.size = Pt(28)
        body_font.color.rgb = RGBColor.from_string("283B36")
        if notes:
            page = slide.notes_slide
            page.notes_text_frame.text = notes
            master_footer = next(ph for ph in deck.notes_master.placeholders
                                 if ph.placeholder_format.type == PP_PLACEHOLDER.FOOTER)
            page.shapes.clone_placeholder(master_footer)
            footer = next(ph for ph in page.placeholders
                          if ph.placeholder_format.type == PP_PLACEHOLDER.FOOTER)
            footer.text = "자료 모임 배포용 꼬리말"
        if title == "실습":
            slide.element.set("show", "0")
    deck.save(path)


if __name__ == "__main__":
    make_briefing(Path(__file__).resolve().parents[1] / "examples" / "briefing.pptx")
