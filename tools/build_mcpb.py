"""Build the portable Claude Desktop extension using Python's standard library."""

import argparse
import hashlib
from pathlib import Path
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "mcpb"
PACKAGE = ROOT / "src" / "hwp_mcp"


def build(output: Path) -> None:
    """Write a deterministic MCPB ZIP containing the runtime and its runtime lockfile."""
    members = {
        "LICENSE": ROOT / "LICENSE",
        "manifest.json": BUNDLE / "manifest.json",
        "pyproject.toml": BUNDLE / "pyproject.toml",
        "uv.lock": BUNDLE / "uv.lock",
        "server/main.py": BUNDLE / "server" / "main.py",
    }
    for name in ("__init__.py", "model.py", "hwp.py", "hwpx.py", "parser.py", "server.py"):
        members[f"server/hwp_mcp/{name}"] = PACKAGE / name

    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        candidate = Path(work) / "bundle.mcpb"
        with ZipFile(candidate, "w", compression=ZIP_STORED) as archive:
            for name, path in sorted(members.items()):
                entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                # All members are text. Normalize line endings across Git checkouts.
                archive.writestr(entry, path.read_text(encoding="utf-8").encode("utf-8"))
        candidate.chmod(0o644)
        candidate.replace(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "hwp-markdown-mcp.mcpb")
    output = parser.parse_args().output
    build(output)
    print(f"{hashlib.sha256(output.read_bytes()).hexdigest()}  {output}")


if __name__ == "__main__":
    main()
