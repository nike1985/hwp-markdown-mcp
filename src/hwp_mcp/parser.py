"""Parse a local document according to its filename extension."""

from pathlib import Path
from stat import S_ISREG

from .hwp import parse_hwp
from .hwpx import parse_hwpx
from .model import Document, DocumentError


def parse_document(file_path: str) -> Document:
    path = Path(file_path).expanduser()
    parsers = {".hwpx": parse_hwpx, ".hwp": parse_hwp}
    parser = parsers.get(path.suffix.lower())
    if parser is None:
        raise DocumentError("Unsupported file format. Expected a .hwpx or .hwp file.")
    try:
        stat = path.stat()
        if not S_ISREG(stat.st_mode):
            raise DocumentError(f"Expected a regular file: {path}")
        document = parser(path)
    except FileNotFoundError as exc:
        raise DocumentError(f"File not found: {path}") from exc
    except PermissionError as exc:
        raise DocumentError(f"Permission denied: {path}") from exc
    except OSError as exc:
        raise DocumentError(f"Could not read {path.name}: {exc}") from exc
    document.size_bytes = stat.st_size
    return document
