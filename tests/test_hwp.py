"""Exercise HWP 5 through the MCP tools using a small in-memory compound file."""

import json
import struct
import zlib

import pytest

from hwp_mcp.model import DocumentError
from hwp_mcp.server import convert_hwp_to_markdown, extract_hwp_tables, get_hwp_info


_FREE, _END, _FAT = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD


def _directory_entry(name, kind, *, child=_FREE, left=_FREE, right=_FREE,
                     start=_END, size=0, color=1):
    entry = bytearray(128)
    encoded = (name + "\0").encode("utf-16le")
    entry[:len(encoded)] = encoded
    struct.pack_into("<HBBIII", entry, 64, len(encoded), kind, color, left, right, child)
    struct.pack_into("<IQ", entry, 116, start, size)
    return entry


def _compound_file(header, doc_info, section):
    # CFB v3: sector 0 = FAT, 1 = mini FAT, 2–3 = directory, 4 onward = mini stream.
    streams = bytearray()
    mini_fat = []
    starts = []
    for stream in (header, doc_info, section):
        start = len(mini_fat)
        starts.append(start)
        count = (len(stream) + 63) // 64
        mini_fat.extend([*range(start + 1, start + count), _END])
        streams.extend(stream.ljust(count * 64, b"\0"))

    directory = b"".join([
        _directory_entry("Root Entry", 5, child=2, start=4, size=len(streams)),
        _directory_entry("DocInfo", 2, start=starts[1], size=len(doc_info), color=0),
        _directory_entry("BodyText", 1, left=1, right=3, child=4),
        _directory_entry("FileHeader", 2, start=starts[0], size=len(header), color=0),
        _directory_entry("Section0", 2, start=starts[2], size=len(section)),
    ]).ljust(1024, b"\0")

    sector_count = (len(streams) + 511) // 512
    fat = [_FAT, _END, 3, _END, *range(5, 4 + sector_count), _END]
    cfb_header = bytearray(512)
    cfb_header[:8] = bytes.fromhex("d0cf11e0a1b11ae1")
    struct.pack_into("<5H", cfb_header, 24, 0x3E, 3, 0xFFFE, 9, 6)
    struct.pack_into("<9I", cfb_header, 40, 0, 1, 2, 0, 4096, 1, 1, _END, 0)
    struct.pack_into("<109I", cfb_header, 76, 0, *([_FREE] * 108))
    return b"".join([
        cfb_header,
        struct.pack("<128I", *fat, *([_FREE] * (128 - len(fat)))),
        struct.pack("<128I", *mini_fat, *([_FREE] * (128 - len(mini_fat)))),
        directory,
        streams.ljust(sector_count * 512, b"\0"),
    ])


def _record(tag, level, payload):
    return struct.pack("<I", tag | level << 10 | len(payload) << 20) + payload


def _paragraph(text, level=0, *, after_table=None):
    body = text.encode("utf-16le")
    flags = 0
    if after_table is not None:
        # An extended inline table control occupies eight UTF-16 code units.
        body += b"\x0b\x00 lbt" + bytes(8) + b"\x0b\x00" + after_table.encode("utf-16le")
        flags = 1 << 11
    body += b"\r\0"
    header = struct.pack("<IIHBBHHHI", len(body) // 2, flags,
                         0, 0, 0, 1, 0, 0, 0)
    return (_record(66, level, header) + _record(67, level + 1, body)
            + _record(68, level + 1, bytes(8)))


def _section():
    rows = [["이름", "수량"], ["연필", "3"]]
    table_control = _record(71, 1, b" lbt" + bytes(40))
    table_header = struct.pack("<I11H", 0, 2, 2, 0, 0, 0, 0, 0, 2, 2, 1, 0)
    records = [_paragraph("구형 문서 본문"), _paragraph("표 앞", after_table="표 뒤"),
               table_control, _record(77, 2, table_header)]
    for row, values in enumerate(rows):
        for col, value in enumerate(values):
            # LIST_HEADER has an eight-byte prefix followed by the cell attributes.
            cell = struct.pack("<II4HII4HHI", 1, 0, col, row, 1, 1, 7200, 2400,
                               0, 0, 0, 0, 1, 7200)
            records.extend([_record(72, 2, cell), _paragraph(value, level=2)])
    records.append(_paragraph("문서 끝"))
    return b"".join(records)


def _deflate(data):
    compressor = zlib.compressobj(wbits=-15)
    return compressor.compress(data) + compressor.flush()


def _write_hwp(tmp_path, *, compressed=False, encrypted=False, section=None):
    flags = int(compressed) | (int(encrypted) << 1)
    header = b"HWP Document File".ljust(32, b"\0") + struct.pack("<II", 0x05000205, flags)
    doc_info = _record(16, 0, struct.pack("<7H3I", 1, 1, 1, 1, 1, 1, 1, 0, 0, 0))
    body = _section() if section is None else section
    if compressed:
        # HWP stores RFC 1951 raw DEFLATE streams, without the zlib wrapper.
        doc_info = _deflate(doc_info)
        body = _deflate(body)
    path = tmp_path / "구형 문서.hwp"
    path.write_bytes(_compound_file(header.ljust(256, b"\0"), doc_info, body))
    return path


@pytest.mark.parametrize("compressed", [False, True], ids=["uncompressed", "deflate"])
def test_hwp_text_tables_and_info(tmp_path, compressed):
    path = _write_hwp(tmp_path, compressed=compressed)
    markdown = convert_hwp_to_markdown(str(path))
    table = "| 이름 | 수량 |\n| --- | --- |\n| 연필 | 3 |"
    assert markdown.split("\n\n") == ["구형 문서 본문", "표 앞", table, "표 뒤", "문서 끝"]
    assert extract_hwp_tables(str(path)) == table
    assert json.loads(extract_hwp_tables(str(path), "json")) == [
        [["이름", "수량"], ["연필", "3"]]
    ]
    info = get_hwp_info(str(path))
    assert info["format"] == "HWP"
    assert info["size_bytes"] == path.stat().st_size
    assert info["table_count"] == 1
    assert info["paragraph_count"] == 7


def test_encrypted_hwp_has_actionable_error(tmp_path):
    path = _write_hwp(tmp_path, encrypted=True)
    with pytest.raises(DocumentError, match=r"(?i)encrypt|password|암호"):
        convert_hwp_to_markdown(str(path))


def test_truncated_hwp_record_has_actionable_error(tmp_path):
    oversized_record = struct.pack("<I", 66 | 100 << 20) + b"\0\0"
    path = _write_hwp(tmp_path, section=oversized_record)
    with pytest.raises(DocumentError, match=r"(?i)corrupt|truncat|손상"):
        convert_hwp_to_markdown(str(path))
