#!/usr/bin/env python3
"""Print the Python, package, and external-tool versions visible to the project."""

from __future__ import annotations

import importlib.metadata
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PYTHON_PACKAGES = [
    ("numpy", "core arrays, masks, and SVD"),
    ("scipy", "scientific computing and signal processing"),
    ("soundfile", "WAV/FLAC audio I/O"),
    ("librosa", "optional STFT, resampling, and audio utilities"),
    ("mir-eval", "optional separation metrics"),
    ("matplotlib", "optional plots"),
    ("pytest", "development tests"),
    ("ruff", "development linting"),
]

TOOLS = [
    ("uv", ["uv", "--version"], "Python environment and lockfile"),
    ("git", ["git", "--version"], "version control"),
    ("make", ["make", "--version"], "project command shortcuts"),
    ("typst", ["typst", "--version"], "report and slides"),
    ("lean", ["lean", "--version"], "formal verification"),
    ("lake", ["lake", "--version"], "Lean build system"),
    ("elan", ["elan", "--version"], "optional non-Nix Lean toolchain manager"),
    ("ffmpeg", ["ffmpeg", "-version"], "optional compressed-audio support"),
    ("pdftotext", ["pdftotext", "-v"], "optional PDF text checks"),
    ("nix", ["nix", "--version"], "optional reproducible toolchain"),
]


def command_version(command: list[str]) -> str:
    """Return the first output line of a version command."""
    try:
        result = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        return f"unavailable ({error})"
    output = (result.stdout or result.stderr).strip().splitlines()
    return output[0] if output else f"exit code {result.returncode}"


def main() -> int:
    print(f"Python: {platform.python_version()} ({sys.executable})")
    pinned = (ROOT / ".python-version").read_text(encoding="utf-8").strip()
    print(f"Pinned Python: {pinned}")
    print(f"Platform: {platform.platform()}")
    print("\nPython packages")
    for package, purpose in PYTHON_PACKAGES:
        try:
            version = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            version = "not installed"
        print(f"  {package:<12} {version:<18} {purpose}")

    print("\nExternal tools")
    for name, command, purpose in TOOLS:
        executable = shutil.which(command[0])
        version = command_version(command) if executable else "not installed"
        print(f"  {name:<10} {version:<60} {purpose}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
