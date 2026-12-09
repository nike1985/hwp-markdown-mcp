import json

import pytest

from kdata_csv_mcp.server import preview_csv


def test_markdown_stops_parsing_after_requested_page(tmp_path):
    path = tmp_path / "catalog.csv"
    path.write_text('id,name\n01,first\n\n02,"second\nline"\n03,"unfinished\n', encoding="utf-8")
    options = {"offset": 1, "limit": 1, "delimiter": ","}
    assert preview_csv(str(path), **options).splitlines()[-1] == "| 02 | second<br>line |"
    # JSON reports a count for the entire file and must parse the remaining record.
    with pytest.raises(ValueError, match="Invalid CSV"):
        preview_csv(str(path), format="json", **options)
    with pytest.raises(ValueError, match="Invalid CSV"):
        preview_csv(str(path), offset=2, limit=1, delimiter=",")


def test_markdown_and_json_use_same_encoding_with_late_cp949_bytes(tmp_path):
    path = tmp_path / "mixed-prefix.csv"
    # C2 A9 is valid in both UTF-8 and CP949 with different text. Only the final
    # row distinguishes the encoding, after an entire decoder chunk of ASCII.
    first = b"\xc2\xa9"
    path.write_bytes(b"code,name\n01," + first + b"\n" + b"02,ascii\n" * 9000
                     + "03,한국어\n".encode("cp949"))
    page = json.loads(preview_csv(str(path), limit=1, format="json"))
    assert page["rows"] == [["01", first.decode("cp949")]]
    assert page["total_rows"] == 9002
    assert preview_csv(str(path), limit=1).splitlines()[-1] == f"| 01 | {first.decode('cp949')} |"
