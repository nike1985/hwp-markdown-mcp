import json
from pathlib import Path

import pytest

from kdata_csv_mcp.server import inspect_csv, preview_csv, search_csv


LIBRARY = str(Path(__file__).resolve().parents[1] / "examples" / "library.csv")
COLUMNS = ["도서관코드", "도서관명", "권역", "개관시간", "비고"]


def test_inspect_cp949_sample():
    info = inspect_csv(LIBRARY)
    assert info["encoding"] == "cp949"
    assert info["delimiter"] == ","
    assert info["columns"] == COLUMNS
    assert info["row_count"] == 3
    assert info["ragged_rows"] == 0


def test_preview_cp949_rows_and_offset():
    page = json.loads(preview_csv(LIBRARY, offset=1, limit=1, format="json"))
    assert page["columns"] == COLUMNS
    assert page["rows"] == [["0042", "가람도서관 솔빛분관", "남부", "10:00", "주말 운영"]]
    assert page["offset"] == 1
    assert page["total_rows"] == 3
    assert json.loads(preview_csv(LIBRARY, offset=3, format="json"))["rows"] == []


def test_search_by_column_and_limit():
    result = search_csv(LIBRARY, "분관", column="도서관명", limit=1)
    assert result["columns"] == COLUMNS
    assert result["matches"] == [{
        "row_number": 1,
        "values": ["0017", "가람도서관 별빛분관", "북부", "09:00", "일반, 아동 열람실"],
    }]
    assert result["truncated"] is True
    assert search_csv(LIBRARY, "분관", limit=2)["truncated"] is False
    assert [m["row_number"] for m in search_csv(LIBRARY, "a동")["matches"]] == [3]
    assert search_csv(LIBRARY, "분관", column="권역")["matches"] == []


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_bom_tsv_multiline_markdown_and_json(tmp_path, encoding):
    path = tmp_path / "공지.tsv"
    path.write_bytes('코드\t공지\r\n007\t"주말|야간\n대여 가능"\r\n'.encode(encoding))
    info = inspect_csv(str(path))
    assert (info["encoding"], info["delimiter"]) == (encoding, "\t")
    assert (info["columns"], info["row_count"]) == (["코드", "공지"], 1)
    assert json.loads(preview_csv(str(path), format="json"))["rows"] == [
        ["007", "주말|야간\n대여 가능"]
    ]
    assert preview_csv(str(path)).splitlines() == [
        "| 코드 | 공지 |", "| --- | --- |", r"| 007 | 주말\|야간<br>대여 가능 |",
    ]
    result = search_csv(str(path), "대여")
    assert [match["row_number"] for match in result["matches"]] == [1]


def test_cp949_extension_characters(tmp_path):
    path = tmp_path / "식단.csv"
    path.write_bytes("코드,메뉴\n010,똠얌꿍\n".encode("cp949"))
    assert json.loads(preview_csv(str(path), format="json"))["rows"] == [["010", "똠얌꿍"]]
    with pytest.raises(ValueError):
        inspect_csv(str(path), encoding="euc-kr")


def test_preserves_duplicate_columns_and_ragged_rows(tmp_path):
    path = tmp_path / "상세.csv"
    path.write_text("기관,기관,값\nA,B\n\nC,D,E,추가\n,,\n", encoding="utf-8")
    info = inspect_csv(str(path), delimiter=",")
    assert info["columns"] == ["기관", "기관", "값"]
    assert (info["row_count"], info["ragged_rows"]) == (3, 2)
    page = json.loads(preview_csv(str(path), format="json", delimiter=","))
    assert page["rows"] == [["A", "B"], ["C", "D", "E", "추가"], ["", "", ""]]
    assert search_csv(str(path), "추가", delimiter=",")["matches"] == [
        {"row_number": 2, "values": ["C", "D", "E", "추가"]}
    ]
    with pytest.raises(ValueError):
        search_csv(str(path), "A", column="기관", delimiter=",")


def test_empty_file(tmp_path):
    path = tmp_path / "empty.csv"
    path.touch()
    info = inspect_csv(str(path))
    assert info["columns"] == []
    assert info["row_count"] == info["ragged_rows"] == 0
    assert json.loads(preview_csv(str(path), format="json"))["rows"] == []
    assert search_csv(str(path), "분관")["matches"] == []


@pytest.mark.parametrize(("tool", "options"), [
    (inspect_csv, {"encoding": "made-up-codec"}),
    (inspect_csv, {"encoding": "utf-8"}),
    (preview_csv, {"format": "html"}),
    (preview_csv, {"offset": -1}),
    (preview_csv, {"limit": 0}),
    (search_csv, {"query": "분관", "limit": 1001}),
    (search_csv, {"query": "분관", "column": "없는 열"}),
])
def test_invalid_options_raise(tool, options):
    with pytest.raises(ValueError):
        tool(LIBRARY, **options)
