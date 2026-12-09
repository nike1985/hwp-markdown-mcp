import io
from pathlib import Path

import pytest

from kdata_csv_mcp.server import inspect_csv, preview_csv


def test_small_markdown_page_does_not_read_the_whole_utf8_csv(tmp_path, monkeypatch):
    path = tmp_path / "도시.csv"
    data = "이름,도시\n하늘,부산\n".encode("utf-8") + b"example,city\n" * 200_000
    path.write_bytes(data)
    bytes_read = 0
    original_open = Path.open

    class MeteredFile(io.FileIO):
        def readinto(self, buffer):
            nonlocal bytes_read
            count = super().readinto(buffer)
            bytes_read += count
            return count

        def readall(self):
            nonlocal bytes_read
            data = super().readall()
            bytes_read += len(data)
            return data

    def open_file(requested_path, mode="r", *args, **kwargs):
        if requested_path == path and mode == "rb":
            return io.BufferedReader(MeteredFile(path, mode))
        return original_open(requested_path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)
    assert preview_csv(str(path), limit=1).splitlines() == [
        "| 이름 | 도시 |", "| --- | --- |", "| 하늘 | 부산 |",
    ]
    # Leave room for delimiter sampling, buffering, and reading the page twice.
    assert 0 < bytes_read < len(data) // 2


def test_ambiguous_prefix_with_pending_cp949_lead_uses_later_evidence(tmp_path):
    path = tmp_path / "경계.csv"
    # The name on the first data row spells '징' in CP949 and '¡' in UTF-8.
    prefix = b"id,name\n0,\xc2\xa1\n"
    # EA B0 81 spells '각' in UTF-8. In CP949 the last byte, 81, needs
    # the following 41 to finish its character across the 64 KiB probe boundary.
    prefix = prefix.ljust(64 * 1024 - 3, b"\n") + b"\xea\xb0\x81"
    path.write_bytes(prefix + b"A\n" + "1,한\n".encode("cp949"))
    assert preview_csv(str(path), limit=1).splitlines()[-1] == "| 0 | 징 |"


def test_unread_malformed_suffix_is_checked_by_full_file_tools(tmp_path):
    path = tmp_path / "손상.csv"
    prefix = "이름,도시\n하늘,부산\n".encode("utf-8")
    path.write_bytes(prefix + b"example,city\n" * 32_768 + b"invalid,\xff\n")
    assert preview_csv(str(path), limit=1).splitlines()[-1] == "| 하늘 | 부산 |"
    with pytest.raises(ValueError, match="decode"):
        preview_csv(str(path), limit=1, format="json")
    with pytest.raises(ValueError, match="decode"):
        inspect_csv(str(path))
