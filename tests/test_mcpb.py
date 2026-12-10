"""Regression coverage for the desktop extension's release archive."""

import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

try:
    import tomllib
except ModuleNotFoundError:  # pytest's locked dependency on Python 3.10
    import tomli as tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_mcpb_matches_current_project_and_rebuilds_identically(tmp_path):
    output = tmp_path / "hwp-markdown-mcp.mcpb"
    command = [sys.executable, str(ROOT / "tools/build_mcpb.py"), "--output", str(output)]
    subprocess.run(command, check=True, cwd=tmp_path)
    first = output.read_bytes()
    subprocess.run(command, check=True, cwd=tmp_path)
    assert output.read_bytes() == first

    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    with ZipFile(output) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        runtime = tomllib.loads(archive.read("pyproject.toml").decode())["project"]
        assert manifest["name"] == project["name"]
        assert manifest["version"] == runtime["version"] == project["version"]
        assert runtime["dependencies"] == project["dependencies"]
        assert runtime["requires-python"] == project["requires-python"]
        assert archive.read(manifest["server"]["entry_point"])
        assert archive.read("uv.lock")
        package_files = {f"server/hwp_mcp/{p.name}" for p in (ROOT / "src/hwp_mcp").glob("*.py")}
        assert set(archive.namelist()) == package_files | {
            "LICENSE", "manifest.json", "pyproject.toml", "uv.lock", "server/main.py",
        }
