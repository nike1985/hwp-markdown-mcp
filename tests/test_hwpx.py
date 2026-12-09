import json
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from hwp_mcp.model import DocumentError
from hwp_mcp.server import convert_hwp_to_markdown, extract_hwp_tables, get_hwp_info


TABLE_MARKDOWN = (
    "| 항목 | 금액 | 비고 |\n"
    "| --- | --- | --- |\n"
    "| 자료 \\| 원본 | 120 | 첫 줄<br>둘째 줄 |"
)
TABLE_ROWS = [["항목", "금액", "비고"], ["자료 | 원본", "120", "첫 줄\n둘째 줄"]]


def test_convert_document(sample_hwpx: Path) -> None:
    markdown = convert_hwp_to_markdown(str(sample_hwpx))
    assert markdown.splitlines()[:3] == ["# 분기 보고서", "", "정산 결과입니다."]
    assert "- 자료 수집" in markdown.splitlines()
    assert "1. 금액 검토" in markdown.splitlines()
    assert markdown.endswith(TABLE_MARKDOWN)
    assert markdown.count("자료 수집") == markdown.count("첫 줄") == 1


def test_extract_tables(sample_hwpx: Path) -> None:
    assert extract_hwp_tables(str(sample_hwpx)) == TABLE_MARKDOWN
    assert json.loads(extract_hwp_tables(str(sample_hwpx), "json")) == [TABLE_ROWS]


def test_document_info(sample_hwpx: Path) -> None:
    info = get_hwp_info(str(sample_hwpx))
    assert info["format"] == "HWPX"
    assert info["size_bytes"] == sample_hwpx.stat().st_size
    # Four text paragraphs, one anchor, and a paragraph in each of the six cells.
    assert info["paragraph_count"] == 11
    assert info["table_count"] == 1
    assert info["metadata"]["title"] == "분기 보고서"
    assert info["metadata"]["author"] == "김하늘"


def test_merged_cells_keep_columns_and_anchors(sample_hwpx: Path) -> None:
    path = sample_hwpx.with_name("merged.hwpx")
    with ZipFile(sample_hwpx) as original, ZipFile(path, "w") as modified:
        for member in original.infolist():
            data = original.read(member)
            if member.filename == "Contents/section0.xml":
                root = ET.fromstring(data)
                row = root.find(".//{*}tr")
                cells = row.findall("{*}tc")
                cells[0].find("{*}cellSpan").set("colSpan", "2")
                row.remove(cells[1])
                data = ET.tostring(root, encoding="utf-8")
            modified.writestr(member, data)
    rows = json.loads(extract_hwp_tables(str(path), "json"))[0]
    assert rows == [["항목", "", "비고"], TABLE_ROWS[1]]
    assert extract_hwp_tables(str(path)).splitlines()[0] == "| 항목 |  | 비고 |"


def test_sections_follow_manifest_spine(tmp_path: Path) -> None:
    path = tmp_path / "순서.hwpx"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        archive.writestr("Contents/content.hpf", """
            <opf:package xmlns:opf="http://www.idpf.org/2007/opf/">
              <opf:manifest>
                <opf:item id="b" href="section2.xml"/>
                <opf:item id="a" href="section10.xml"/>
              </opf:manifest>
              <opf:spine><opf:itemref idref="a"/><opf:itemref idref="b"/></opf:spine>
            </opf:package>""")
        for number, label in [(2, "다음"), (10, "시작")]:
            archive.writestr(f"Contents/section{number}.xml", f"""
                <hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section"
                        xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">
                  <hp:p><hp:run><hp:t>{label}</hp:t></hp:run></hp:p>
                </hs:sec>""")
    assert convert_hwp_to_markdown(str(path)) == "시작\n\n다음"


def test_damaged_zip(tmp_path: Path) -> None:
    path = tmp_path / "damaged.hwpx"
    path.write_bytes(b"broken ZIP")
    with pytest.raises(DocumentError, match="HWPX"):
        convert_hwp_to_markdown(str(path))


def test_damaged_section_xml(tmp_path: Path) -> None:
    path = tmp_path / "damaged-section.hwpx"
    with ZipFile(path, "w") as archive:
        archive.writestr("Contents/section0.xml", "<sec><p>")
    with pytest.raises(DocumentError, match="section0.xml"):
        get_hwp_info(str(path))


def test_nested_table_preserves_inner_grid_and_surrounding_text(tmp_path: Path) -> None:
    path = tmp_path / "중첩표.hwpx"
    section = """
        <sec><p><run><tbl rowCnt="1" colCnt="1"><tr><tc><subList><p><run>
          <t>전</t><tbl rowCnt="1" colCnt="2"><tr>
            <tc><subList><p><run><t>가</t></run></p></subList></tc>
            <tc><subList><p><run><t>나</t></run></p></subList></tc>
          </tr></tbl><t>후</t>
        </run></p></subList></tc></tr></tbl></run></p></sec>
    """
    with ZipFile(path, "w") as archive:
        archive.writestr("Contents/section0.xml", section)
    assert json.loads(extract_hwp_tables(str(path), "json")) == [
        [["전\n가 / 나\n후"]], [["가", "나"]]
    ]
    assert convert_hwp_to_markdown(str(path)) == "| 전<br>가 / 나<br>후 |\n| --- |"
