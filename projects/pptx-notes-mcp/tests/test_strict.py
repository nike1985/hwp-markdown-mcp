"""Build a Strict slide deck from the redistributable example and exercise all three tools."""

import json
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from pptx import Presentation

from pptx_notes_mcp.parser import PresentationError
from pptx_notes_mcp.server import inspect_presentation, read_slide_notes, search_slide_notes


OOXML = "http://schemas.openxmlformats.org/"
STRICT = "http://purl.oclc.org/ooxml/"
OFFICE_RELS = OOXML + "officeDocument/2006/relationships"
NAMESPACES = {
    OOXML + "presentationml/2006/main": STRICT + "presentationml/main",
    OOXML + "drawingml/2006/main": STRICT + "drawingml/main",
    OFFICE_RELS: STRICT + "officeDocument/relationships",
    OOXML + "officeDocument/2006/extended-properties": STRICT + "officeDocument/extendedProperties",
    OOXML + "officeDocument/2006/docPropsVTypes": STRICT + "officeDocument/docPropsVTypes",
}
NOTES = "질문 · こんにちは · Café\n" + STRICT + "drawingml/main\n" + OFFICE_RELS
PERCENT_ATTRIBUTES = {
    "tint": ("val",), "shade": ("val",), "alpha": ("val",), "satMod": ("val",), "spcPct": ("val",),
    "gs": ("pos",), "fillToRect": ("l", "t", "r", "b"), "restoredLeft": ("sz",), "restoredTop": ("sz",),
}


def _strict_qname(name):
    if name.startswith("{"):
        uri, local = name[1:].split("}")
        return f"{{{NAMESPACES.get(uri, uri)}}}{local}"
    return name


def _strict_xml(xml):
    root = ET.fromstring(xml)
    for node in root.iter():
        node.tag = _strict_qname(node.tag)
        for key in list(node.attrib):
            node.set(_strict_qname(key), node.attrib.pop(key))
        if node.tag == f"{{{OOXML}package/2006/relationships}}Relationship":
            kind = node.get("Type")
            if kind.startswith(OFFICE_RELS + "/"):
                suffix = kind[len(OFFICE_RELS):].replace("extended-properties", "extendedProperties")
                node.set("Type", NAMESPACES[OFFICE_RELS] + suffix)
            elif kind == OOXML + "package/2006/relationships/metadata/thumbnail":
                node.set("Type", NAMESPACES[OFFICE_RELS] + "/metadata/thumbnail")
        # Strict expresses these theme and view percentages with a percent sign.
        for key in PERCENT_ATTRIBUTES.get(node.tag.rsplit("}", 1)[-1], ()):
            if key in node.attrib:
                node.set(key, f"{int(node.attrib[key]) / 1000:g}%")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def _write_strict(path, edit=None):
    original = Path(__file__).resolve().parents[1] / "examples" / "briefing.pptx"
    deck = Presentation(original)
    deck.core_properties.title = "세 언어 워크숍"
    deck.slides[1].notes_slide.notes_text_frame.text = NOTES
    order = deck.slides._sldIdLst
    order.insert(0, order[1])  # Hidden slide2.xml is first in presentation order.
    if edit is not None:
        edit(deck)
    source = BytesIO()
    deck.save(source)
    with ZipFile(source) as src, ZipFile(path, "w", ZIP_DEFLATED) as dest:
        for name in src.namelist():
            data = src.read(name)
            if name.endswith((".xml", ".rels")) and name not in {"[Content_Types].xml", "docProps/core.xml"}:
                data = _strict_xml(data)
            dest.writestr(name, data)


def test_strict_presentation(tmp_path):
    path = str(tmp_path / "Strict 발표.pptx")
    _write_strict(path)
    assert inspect_presentation(path) == {
        "title": "세 언어 워크숍", "slide_count": 3, "noted_slide_count": 2, "hidden_slide_count": 1,
    }
    page = json.loads(read_slide_notes(path, format="json"))
    slides = page["slides"]
    assert [(s["slide_number"], s["title"], s["hidden"]) for s in slides] == [
        (1, "실습", True), (2, "첫 모임", False), (3, "마무리", False),
    ]
    assert slides[0]["notes"] == NOTES
    assert "오늘의 목표" in slides[1]["notes"]
    assert slides[2]["notes"] == ""
    assert search_slide_notes(path, "こんにちは · CAFÉ") == {"matches": [slides[0]], "truncated": False}
    assert search_slide_notes(path, "こんにちは", include_hidden=False)["matches"] == []


def test_missing_slide_relationship(tmp_path):
    def break_reference(deck):
        deck.slides._sldIdLst[0].set(f"{{{OFFICE_RELS}}}id", "rIdMissing")

    path = str(tmp_path / "missing.pptx")
    _write_strict(path, break_reference)
    with pytest.raises(PresentationError, match="Invalid or unsupported PowerPoint package"):
        read_slide_notes(path)


def test_external_notes_are_ignored(tmp_path):
    def link_external_notes(deck):
        part = deck.slides[0].part
        role = OFFICE_RELS + "/notesSlide"
        rel = next(rel for rel in part.rels.values() if rel.reltype == role)
        part.drop_rel(rel.rId)
        part.relate_to("http://127.0.0.1/notes.xml", role, is_external=True)

    path = str(tmp_path / "external.pptx")
    _write_strict(path, link_external_notes)
    with patch("socket.socket.connect", side_effect=AssertionError("Unexpected external I/O")) as connect:
        page = json.loads(read_slide_notes(path, format="json"))
    connect.assert_not_called()
    assert page["slides"][0]["notes"] == ""
    assert "오늘의 목표" in page["slides"][1]["notes"]
