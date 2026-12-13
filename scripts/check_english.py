#!/usr/bin/env python3
"""Fail when human-facing repository text contains Cyrillic characters.

This is a conservative repository-policy check, not a complete language
detector. It prevents Russian prose from being reintroduced into documents,
templates, planning files, or agent instructions.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_SUFFIXES = {
    ".bib",
    ".csv",
    ".lean",
    ".md",
    ".nix",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".typ",
}
EXCLUDED_DIRECTORIES = {
    ".direnv",
    ".git",
    ".lake",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "node_modules",
    "result",
    "vendor",
    "venv",
}
CYRILLIC_RANGES = ((0x0401, 0x0401), (0x0410, 0x044F), (0x0451, 0x0451))


def is_cyrillic(character: str) -> bool:
    """Return whether a character belongs to the basic Cyrillic Unicode ranges."""
    codepoint = ord(character)
    return any(start <= codepoint <= end for start, end in CYRILLIC_RANGES)


def iter_text_files() -> list[Path]:
    """Return candidate text files below the repository root."""
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in TEXT_SUFFIXES:
            continue
        if any(part in EXCLUDED_DIRECTORIES for part in path.relative_to(ROOT).parts):
            continue
        files.append(path)
    return sorted(files)


def find_cyrillic(path: Path) -> list[tuple[int, str]]:
    """Return line numbers and text snippets containing Cyrillic."""
    findings: list[tuple[int, str]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return findings
    for number, line in enumerate(lines, start=1):
        if any(is_cyrillic(character) for character in line):
            findings.append((number, line.strip()))
    return findings


def main() -> int:
    failures: list[str] = []
    files = iter_text_files()
    for path in files:
        for number, line in find_cyrillic(path):
            failures.append(f"{path.relative_to(ROOT)}:{number}: {line}")

    if failures:
        print("Cyrillic text found in human-facing files:", file=sys.stderr)
        print("\n".join(failures), file=sys.stderr)
        return 1

    print(f"English-text policy passed: scanned {len(files)} text files; no Cyrillic found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
