"""Extract speaker notes in presentation order from a local .pptx file."""

from __future__ import annotations

import os
import zipfile
import zlib
from pathlib import Path
from stat import S_ISREG
from typing import BinaryIO

from pptx import Presentation
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.exc import PythonPptxError
from pptx.slide import Slide

from .model import Deck, SlideNotes, note_text
from .strict import read_strict

_FILE_LIMIT = 64 * 1024 * 1024
_EXPANDED_LIMIT = 256 * 1024 * 1024
_OLE_SIGNATURE = bytes.fromhex("d0 cf 11 e0 a1 b1 1a e1")
_TITLE_TYPES = {PP_PLACEHOLDER.TITLE, PP_PLACEHOLDER.CENTER_TITLE, PP_PLACEHOLDER.VERTICAL_TITLE}


class PresentationError(ValueError):
    """A local file cannot be opened as an unencrypted PowerPoint presentation."""


def _validate_and_read_strict(stream: BinaryIO) -> Deck | None:
    if os.fstat(stream.fileno()).st_size > _FILE_LIMIT:
        raise PresentationError("Presentation exceeds the 64 MiB input limit.")
    if stream.read(8) == _OLE_SIGNATURE:
        raise PresentationError(
            "Encrypted Office files and legacy .ppt files are unsupported. "
            "Save an unencrypted .pptx copy in PowerPoint."
        )
    with zipfile.ZipFile(stream) as archive:
        members = archive.infolist()
        if any(member.flag_bits & 1 for member in members):
            raise PresentationError("Encrypted PowerPoint package. Save an unencrypted .pptx copy.")
        if sum(member.file_size for member in members) > _EXPANDED_LIMIT:
            raise PresentationError("Expanded presentation exceeds the 256 MiB limit.")
        if len({member.filename for member in members}) != len(members):
            raise PresentationError("Invalid PowerPoint package: duplicate ZIP member names.")
        deck = read_strict(archive)
    stream.seek(0)
    return deck


def _slide_title(slide: Slide) -> str:
    for shape in slide.placeholders:
        placeholder = shape.placeholder_format
        kind = placeholder.type
        if placeholder.element.get("type") is None:
            layout_shape = slide.slide_layout.placeholders.get(idx=placeholder.idx)
            if layout_shape is not None:
                kind = layout_shape.placeholder_format.type
        if kind in _TITLE_TYPES and shape.has_text_frame:
            return note_text(shape.text).strip()
    return ""


def _extract_slide(number: int, slide: Slide) -> SlideNotes:
    notes = ""
    # Accessing slide.notes_slide alone would create a notes slide in memory.
    if slide.has_notes_slide:
        frame = slide.notes_slide.notes_text_frame
        if frame is not None:
            notes = note_text(frame.text)
    hidden = slide.element.get("show", "1").lower() in {"0", "false"}
    return SlideNotes(number, _slide_title(slide), notes, hidden)


def load_presentation(file_path: str) -> Deck:
    path = Path(file_path).expanduser()
    if path.suffix.lower() != ".pptx":
        raise PresentationError("Expected a .pptx PowerPoint presentation.")
    try:
        if not S_ISREG(path.stat().st_mode):
            raise PresentationError(f"Expected a regular presentation file: {path}")
        with path.open("rb") as stream:
            strict_deck = _validate_and_read_strict(stream)
            if strict_deck is not None:
                return strict_deck
            presentation = Presentation(stream)
            slides = [_extract_slide(number, slide) for number, slide in enumerate(presentation.slides, 1)]
            return Deck(presentation.core_properties.title or "", slides)
    except PresentationError:
        raise
    except FileNotFoundError as exc:
        raise PresentationError(f"Presentation file not found: {path}") from exc
    except OSError as exc:
        raise PresentationError(f"Cannot read presentation {path.name}: {exc}") from exc
    except (
        zipfile.BadZipFile, zlib.error, PythonPptxError, SyntaxError, ValueError,
        KeyError, IndexError, AttributeError, TypeError, RuntimeError, EOFError,
    ) as exc:
        raise PresentationError(f"Invalid or unsupported PowerPoint package: {path.name}") from exc
