"""Presentation data shared by the Strict and Transitional readers."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SlideNotes:
    slide_number: int
    title: str
    notes: str
    hidden: bool


@dataclass
class Deck:
    title: str
    slides: list[SlideNotes]


def note_text(value: str) -> str:
    # python-pptx represents DrawingML soft line breaks with a vertical tab.
    return value.replace("\v", "\n") if value.strip() else ""
