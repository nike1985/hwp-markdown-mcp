from zipfile import ZipFile

import pytest

from hwp_mcp.model import DocumentError
from hwp_mcp.server import convert_hwp_to_markdown, extract_hwp_tables, get_hwp_info


def test_path_errors(tmp_path):
    with pytest.raises(DocumentError, match="File not found"):
        get_hwp_info(str(tmp_path / "absent.hwp"))
    with pytest.raises(DocumentError, match="Unsupported file format"):
        convert_hwp_to_markdown(str(tmp_path / "notes.txt"))


def test_no_tables_in_uppercase_hwpx(tmp_path):
    path = tmp_path / "본문.HWPX"
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "Contents/section0.xml",
            '<hs:sec xmlns:hs="http://www.hancom.co.kr/hwpml/2011/section" '
            'xmlns:hp="http://www.hancom.co.kr/hwpml/2011/paragraph">'
            "<hp:p><hp:run><hp:t>본문</hp:t></hp:run></hp:p></hs:sec>",
        )
    assert extract_hwp_tables(str(path)) == ""
    assert extract_hwp_tables(str(path), "json") == "[]"
    assert get_hwp_info(str(path))["format"] == "HWPX"
