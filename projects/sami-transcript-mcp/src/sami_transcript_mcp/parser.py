"""Local SAMI and SubRip readers. Cue times are in milliseconds."""

from __future__ import annotations

import codecs
import re
from bisect import bisect_right
from collections.abc import Iterator
from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from stat import S_ISREG

_MAX_BYTES = 32 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class Cue:
    start_ms: int
    end_ms: int | None
    text: str


@dataclass
class Subtitles:
    format: str
    encoding: str
    tracks: dict[str, list[Cue]]

    def select(self, name: str | None) -> tuple[str, list[Cue]]:
        if name is None:
            return next(iter(self.tracks.items()))
        for key, cues in self.tracks.items():
            if key.casefold() == name.strip().casefold():
                return key, cues
        raise ValueError(f"Unknown track {name!r}. Available tracks: {', '.join(self.tracks)}")


def _clean(text: str) -> str:
    return "\n".join(" ".join(line.split()) for line in text.split("\n")).strip()


class _Sami(HTMLParser):
    """Build each track in event order, then apply unattributed caption clears."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.time: int | None = None
        self.track: str | None = None
        self.parts: list[str] = []
        self.paragraphs: dict[str, str] = {}
        self.names: dict[str, str] = {}
        self.tracks: dict[str, list[Cue]] = {}
        self.active: dict[str, tuple[int, str]] = {}
        self.last_times: dict[str, int] = {}
        self.bare_nbsp = False
        self.global_clears: set[int] = set()

    def _end_paragraph(self) -> None:
        if self.track is not None:
            key = self.track.casefold()
            self.names.setdefault(key, self.track)
            text = _clean("".join(self.parts))
            # Several P elements at one SYNC can form a multi-line cue.
            if text:
                previous = self.paragraphs.get(key)
                self.paragraphs[key] = previous + "\n" + text if previous else text
            else:
                self.paragraphs.setdefault(key, "")
        self.parts.clear()
        self.track = None

    def _end_sync(self) -> None:
        if self.time is None:
            return
        self._end_paragraph()
        if self.bare_nbsp and not self.paragraphs:
            self.global_clears.add(self.time)
        self.bare_nbsp = False
        for key, text in self.paragraphs.items():
            name = self.names[key]
            if self.time < self.last_times.get(key, 0):
                raise ValueError(
                    f"Invalid SAMI SYNC: timestamps must be in reading order within track {name!r}."
                )
            self.last_times[key] = self.time
            previous = self.active.pop(key, None)
            if previous is not None:
                start, prior_text = previous
                if start < self.time:
                    self.tracks[name].append(Cue(start, self.time, prior_text))
            if text:
                self.tracks.setdefault(name, [])
                self.active[key] = (self.time, text)
        self.paragraphs.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "sync":
            attributes = dict(attrs)
            start = (attributes.get("start") or "").strip()
            if not start.isascii() or not start.isdecimal():
                raise ValueError("Invalid SAMI SYNC: Start must be a nonnegative millisecond value.")
            self._end_sync()
            self.time = int(start)
        elif self.time is not None and tag == "p":
            self._end_paragraph()
            attributes = dict(attrs)
            name = attributes.get("class") or attributes.get("lang") or attributes.get("id") or "default"
            self.track = name.strip().split()[0] if name.strip() else "default"
        elif self.track is not None and tag == "br":
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p":
            self._end_paragraph()
        elif tag in {"body", "sami"}:
            self._end_sync()
            self.time = None

    def handle_data(self, data: str) -> None:
        if self.time is None:
            return
        if self.track is None:
            if not data.strip():
                if "\xa0" in data:
                    self.bare_nbsp = True
                return
            self.track = "default"
        # Physical newlines are whitespace in SAMI HTML. BR carries the break.
        self.parts.append(re.sub(r"[\r\n]+", " ", data))

    def result(self) -> dict[str, list[Cue]]:
        self.close()
        self._end_sync()
        for key, (start, text) in self.active.items():
            self.tracks[self.names[key]].append(Cue(start, None, text))
        if self.global_clears:
            # Language streams can be serialized in groups. A global clear may
            # appear before or after the track it affects in the source file.
            clears = sorted(self.global_clears)
            for cues in self.tracks.values():
                for i, cue in enumerate(cues):
                    index = bisect_right(clears, cue.start_ms)
                    if index < len(clears) and (cue.end_ms is None or clears[index] < cue.end_ms):
                        cues[i] = Cue(cue.start_ms, clears[index], cue.text)
        return {name: cues for name, cues in self.tracks.items() if cues}


_TIMESTAMP = r"(\d+):([0-5]\d):([0-5]\d)(?:[,.](\d{1,3}))?"
_SRT_TIME = re.compile(rf"\s*{_TIMESTAMP}\s*-->\s*{_TIMESTAMP}(?:\.|\s+.*)?\s*")
_SRT_CLOCK_ARROW = re.compile(r"\s*\d+:\d+:[\d.,]+\s*-->\s*")
# Match known SubRip styling only. Angle brackets are also used for sound
# descriptions and speaker labels, and those are part of the transcript.
_SRT_MARKUP = re.compile(
    r"""<(?P<closing>/)?(?P<tag>b|i|u|s|strike|font|br|em|strong|span|sub|sup|small|big)"""
    r"""(?:\s+[\w:.-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"'<>]+))*\s*/?>""",
    re.IGNORECASE,
)


def _milliseconds(parts: tuple[str, ...]) -> int:
    hours, minutes, seconds, fraction = parts
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int(fraction.ljust(3, "0"))


def _srt_text(lines: list[str]) -> str:
    def replace_tag(match: re.Match) -> str:
        return "\n" if match["tag"].lower() == "br" and not match["closing"] else ""

    return _clean(unescape(_SRT_MARKUP.sub(replace_tag, "\n".join(lines))))


def _srt_blocks(text: str) -> Iterator[tuple[re.Match, list[str]]]:
    """A timing line starts a cue. Blank lines can also occur inside dialogue."""
    timing = None
    lines: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        next_timing = _SRT_TIME.fullmatch(line)
        if next_timing is None:
            clock_arrow = _SRT_CLOCK_ARROW.match(line)
            if clock_arrow:
                numbered = bool(lines and lines[-1].strip().isdecimal())
                if numbered or re.match(r"\d+:\d+:", line[clock_arrow.end():]):
                    raise ValueError(f"Invalid SRT timing at line {number}.")
            lines.append(line)
            continue

        # Some exports put a blank line between the index and its timing.
        # A number attached to the previous dialogue before a blank is text.
        adjacent = bool(lines and lines[-1].strip())
        while lines and not lines[-1].strip():
            lines.pop()
        separated = len(lines) > 1 and not lines[-2].strip()
        if lines and lines[-1].strip().isdecimal() and (adjacent or timing is None or separated):
            lines.pop()
        if timing is not None:
            yield timing, lines
        elif any(line.strip() for line in lines):
            raise ValueError("Invalid SRT timing in block 1.")
        timing = next_timing
        lines = []

    if timing is None:
        raise ValueError("Invalid SRT timing in block 1.")
    yield timing, lines


def _srt(text: str) -> dict[str, list[Cue]]:
    cues = []
    for number, (timing, lines) in enumerate(_srt_blocks(text), 1):
        groups = timing.groups(default="0")
        start, end = _milliseconds(groups[:4]), _milliseconds(groups[4:])
        if end <= start:
            raise ValueError(f"Invalid SRT interval in block {number}: end must be after start.")
        content = _srt_text(lines)
        if content:
            cues.append(Cue(start, end, content))
    return {"default": sorted(cues, key=lambda cue: cue.start_ms)} if cues else {}


def _decode(data: bytes) -> tuple[str, str]:
    if data.startswith((codecs.BOM_UTF16_BE, codecs.BOM_UTF16_LE)):
        encodings = ("utf-16",)
    elif data.startswith(codecs.BOM_UTF8):
        encodings = ("utf-8-sig",)
    else:
        encodings = ("utf-8", "cp949")
    for encoding in encodings:
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise ValueError("Invalid subtitle encoding. Use UTF-8, UTF-16 with BOM, or CP949.")


def load_subtitles(file_path: str) -> Subtitles:
    path = Path(file_path).expanduser()
    extension = path.suffix.lower()
    if extension not in {".smi", ".sami", ".srt"}:
        raise ValueError("Expected a .smi, .sami or .srt subtitle file.")
    try:
        if not S_ISREG(path.stat().st_mode):
            raise ValueError(f"Expected a regular subtitle file: {path}")
        with path.open("rb") as stream:
            data = stream.read(_MAX_BYTES + 1)
    except OSError as exc:
        raise ValueError(f"Could not read subtitle file {path}: {exc.strerror}") from exc
    if len(data) > _MAX_BYTES:
        raise ValueError("Subtitle file exceeds 32 MiB.")
    text, encoding = _decode(data)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if extension == ".srt":
        source_format = "SRT"
        tracks = _srt(text)
    else:
        source_format = "SAMI"
        parser = _Sami()
        parser.feed(text)
        tracks = parser.result()
    if not tracks:
        raise ValueError(f"No readable timed cues in {source_format} file {path.name!r}.")
    return Subtitles(source_format, encoding, tracks)
