"""Install public wheels and run their matching sdist tests from Korean paths."""

import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen


PACKAGES = ("kdata-csv-mcp", "sami-transcript-mcp", "pptx-notes-mcp")


def latest_version(package: str, tags: list[str]) -> str:
    pattern = re.compile(rf"{re.escape(package)}-v(\d+)\.(\d+)\.(\d+)")
    versions = [tuple(map(int, match.groups())) for tag in tags if (match := pattern.fullmatch(tag))]
    if not versions:
        raise ValueError(f"No public stable release tag found for {package}")
    return ".".join(map(str, max(versions)))


def verify_wheel(repository: str, package: str, version: str, directory: Path) -> None:
    tag = f"{package}-v{version}"
    base = f"https://github.com/{repository}/releases/download/{tag}"
    distribution = f"{package.replace('-', '_')}-{version}"
    wheel = f"{base}/{distribution}-py3-none-any.whl"
    venv = directory / package / "설치 환경"
    data = directory / package / "예제 자료"
    data.mkdir(parents=True)
    print(f"Testing {tag}\n  environment: {venv}\n  fixtures: {data}", flush=True)
    subprocess.run(["uv", "venv", "--python", sys.executable, venv], check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(["uv", "pip", "install", "--python", python, wheel, "pytest>=8,<10"], check=True)

    # Extract the tagged tests and examples only. Imports must resolve to the wheel.
    with urlopen(f"{base}/{distribution}.tar.gz", timeout=60) as response:
        with tarfile.open(fileobj=response, mode="r|gz") as archive:
            for member in archive:
                if member.isfile() and member.name.startswith((
                    f"{distribution}/tests/", f"{distribution}/examples/",
                )):
                    archive.extract(member, data, filter="data")
    tests = data / distribution / "tests"
    if not (tests / "test_stdio.py").is_file():
        raise ValueError(f"Missing the console stdio test for {tag}")
    subprocess.run([python, "-I", "-m", "pytest", "-q", tests], cwd=data, check=True)


if __name__ == "__main__":
    # GitHub captures logs through a pipe, which can default to ANSI on Windows.
    sys.stdout.reconfigure(encoding="utf-8")
    tags = Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()
    with tempfile.TemporaryDirectory() as temp:
        for package in PACKAGES:
            verify_wheel(sys.argv[1], package, latest_version(package, tags), Path(temp))
