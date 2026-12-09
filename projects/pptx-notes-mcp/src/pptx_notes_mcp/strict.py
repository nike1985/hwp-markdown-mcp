"""Read the presentation and speaker-note parts of a Strict OOXML package."""

from __future__ import annotations

import posixpath
from collections.abc import Iterator
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .model import Deck, SlideNotes, note_text


_STRICT = "http://purl.oclc.org/ooxml"
_P = "{" + _STRICT + "/presentationml/main}"
_A = "{" + _STRICT + "/drawingml/main}"
_REL = _STRICT + "/officeDocument/relationships"
_OPC = "http://schemas.openxmlformats.org/package/2006/relationships"
_CORE = _OPC + "/metadata/core-properties"
_CORE_ROOT = "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}coreProperties"
_RELEVANT_RELATIONS = {
    _CORE, _REL + "/officeDocument", _REL + "/slide", _REL + "/slideLayout", _REL + "/notesSlide",
}
_TITLE_TYPES = {"title", "ctrTitle", "vertTitle"}
_Relationships = dict[str, tuple[str, str]]


def _relationships(archive: ZipFile, owner: str) -> _Relationships:
    folder, filename = posixpath.split(owner)
    rels_part = posixpath.join(folder, "_rels", filename + ".rels")
    try:
        stream = archive.open(rels_part)
    except KeyError:
        return {}
    with stream:
        root = ET.parse(stream).getroot()
    if root.tag != f"{{{_OPC}}}Relationships":
        raise ValueError(f"Unexpected relationships root in {rels_part}.")
    relationships = {}
    for rel in root.findall(f"{{{_OPC}}}Relationship"):
        kind = rel.attrib["Type"]
        if kind not in _RELEVANT_RELATIONS or rel.get("TargetMode") == "External":
            continue
        target = urlsplit(rel.attrib["Target"])
        if target.scheme or target.netloc:
            continue
        if not target.path or rel.get("TargetMode", "Internal") != "Internal":
            raise ValueError(f"Invalid internal relationship in {rels_part}.")
        # OPC targets are relative to the owning part, or absolute from the
        # package root. They are ZIP member names, never local filesystem paths.
        part = posixpath.normpath(posixpath.join(folder, target.path)).lstrip("/")
        if part == ".." or part.startswith("../"):
            raise ValueError("Relationship points outside the PowerPoint package.")
        rel_id = rel.attrib["Id"]
        if rel_id in relationships:
            raise ValueError(f"Duplicate relationship ID in {rels_part}.")
        relationships[rel_id] = (kind, part)
    return relationships


def _target(relationships: _Relationships, kind: str) -> str | None:
    return next((part for rel_type, part in relationships.values() if rel_type == kind), None)


def _xml(archive: ZipFile, part: str, expected_root: str) -> ET.Element:
    with archive.open(part) as stream:
        root = ET.parse(stream).getroot()
    if root.tag != expected_root:
        raise ValueError(f"Unexpected XML root in {part}.")
    return root


def _placeholders(root: ET.Element) -> Iterator[tuple[ET.Element, ET.Element]]:
    for shape in root.findall(f"{_P}cSld/{_P}spTree/{_P}sp"):
        ph = shape.find(f"{_P}nvSpPr/{_P}nvPr/{_P}ph")
        if ph is not None:
            yield shape, ph


def _shape_text(shape: ET.Element) -> str:
    paragraphs = []
    for paragraph in shape.findall(f"{_P}txBody/{_A}p"):
        fragments = []
        for child in paragraph:
            if child.tag in {_A + "r", _A + "fld"}:
                fragments.append(child.findtext(_A + "t", ""))
            elif child.tag == _A + "br":
                fragments.append("\n")
        paragraphs.append("".join(fragments))
    return "\n".join(paragraphs)


def _slide_title(
    archive: ZipFile, slide: ET.Element, layout: str | None, layouts: dict[str, dict[str, str]]
) -> str:
    for shape, ph in _placeholders(slide):
        kind = ph.get("type")
        if kind is None and layout:
            if layout not in layouts:
                root = _xml(archive, layout, _P + "sldLayout")
                layouts[layout] = {
                    p.get("idx", "0"): p.get("type", "obj") for _, p in _placeholders(root)
                }
            kind = layouts[layout].get(ph.get("idx", "0"))
        if kind in _TITLE_TYPES and shape.find(_P + "txBody") is not None:
            return _shape_text(shape).strip()
    return ""


def _notes(archive: ZipFile, part: str | None) -> str:
    if part:
        root = _xml(archive, part, _P + "notes")
        for shape, ph in _placeholders(root):
            if ph.get("type") == "body":
                return note_text(_shape_text(shape))
    return ""


def read_strict(archive: ZipFile) -> Deck | None:
    """Return a Strict deck, or None to let python-pptx handle Transitional."""
    root_rels = _relationships(archive, "")
    main = _target(root_rels, _REL + "/officeDocument")
    if main is None:
        return None
    presentation = _xml(archive, main, _P + "presentation")
    rels = _relationships(archive, main)
    layouts: dict[str, dict[str, str]] = {}
    slides = []
    for number, entry in enumerate(presentation.findall(f"{_P}sldIdLst/{_P}sldId"), 1):
        kind, part = rels[entry.attrib[f"{{{_REL}}}id"]]
        if kind != _REL + "/slide":
            raise ValueError("Slide ID does not refer to a slide part.")
        slide = _xml(archive, part, _P + "sld")
        links = _relationships(archive, part)
        title = _slide_title(archive, slide, _target(links, _REL + "/slideLayout"), layouts)
        notes = _notes(archive, _target(links, _REL + "/notesSlide"))
        hidden = slide.get("show", "1").lower() in {"0", "false"}
        slides.append(SlideNotes(number, title, notes, hidden))
    core = _target(root_rels, _CORE)
    title = ""
    if core:
        root = _xml(archive, core, _CORE_ROOT)
        title = root.findtext("{http://purl.org/dc/elements/1.1/}title", "")
    return Deck(title, slides)
