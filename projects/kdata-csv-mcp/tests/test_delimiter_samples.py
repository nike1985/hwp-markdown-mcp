import csv
import json

import pytest

from kdata_csv_mcp.server import inspect_csv, preview_csv


@pytest.mark.parametrize("separator", [";", "\t"])
def test_ragged_rows_with_commas_in_header(tmp_path, separator):
    path = tmp_path / "지역별 집계.csv"
    header = ["지점", "노트, 메모, 특이사항", "건수"]
    data = [["서울", "첫 기록", "1"], ["부산", "두 번째", "2"], ["인천", "누락"]]
    with path.open("w", newline="", encoding="cp949") as stream:
        csv.writer(stream, delimiter=separator).writerows([header, *data])

    info = inspect_csv(str(path))
    assert info["delimiter"] == separator
    assert info["columns"] == header
    assert info["ragged_rows"] == 1
    assert json.loads(preview_csv(str(path), format="json"))["rows"] == data
