#!/usr/bin/env python3
"""Clone pinned third-party reference implementations into 3rd_party/vendor/.

Only entries with ``kind = "reference"`` are fetched. PyPI tools are handled by
``uv`` and external artefacts are documented only. Clones are Git-ignored and
are never imported by the project package.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "MANIFEST.toml"
VENDOR = ROOT / "vendor"
REVISION_RE = re.compile(r"^[0-9a-f]{40}$")


def load_entries() -> list[dict]:
    with MANIFEST.open("rb") as handle:
        data = tomllib.load(handle)
    return data.get("third_party", [])


def git(*args: str, cwd: Path | None = None) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def fetch(entry: dict, *, dry_run: bool) -> int:
    slug = entry["slug"]
    url = entry["upstream_url"]
    revision = entry["upstream_revision"]
    target = VENDOR / slug

    if not REVISION_RE.match(revision):
        print(f"skip {slug}: revision {revision!r} is not a full commit SHA")
        return 1

    if target.exists():
        head = git("rev-parse", "HEAD", cwd=target)
        if head == revision:
            print(f"ok   {slug}: already at {revision[:12]}")
            return 0
        print(f"warn {slug}: {target} exists at {head[:12]}, expected {revision[:12]}")
        print("     remove it and re-run to refresh")
        return 1

    if dry_run:
        print(f"plan {slug}: clone {url} at {revision[:12]} -> {target}")
        return 0

    VENDOR.mkdir(parents=True, exist_ok=True)
    print(f"clone {slug}: {url}")
    subprocess.run(["git", "clone", "--quiet", url, str(target)], check=True)
    git("checkout", "--quiet", revision, cwd=target)
    head = git("rev-parse", "HEAD", cwd=target)
    if head != revision:
        print(f"FAIL {slug}: checkout is {head}, expected {revision}")
        return 1
    print(f"ok   {slug}: {head[:12]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="list reference entries")
    parser.add_argument("--dry-run", action="store_true", help="show what would be cloned")
    parser.add_argument("--only", action="append", default=[], help="fetch only this slug")
    args = parser.parse_args()

    entries = [
        entry
        for entry in load_entries()
        if entry.get("kind") == "reference" and entry.get("status") == "reference-only"
    ]
    if args.list:
        for entry in entries:
            print(f"{entry['slug']:20} {entry['upstream_revision'][:12]} {entry['upstream_url']}")
        return 0

    selected = [e for e in entries if not args.only or e["slug"] in args.only]
    if not selected:
        print("no reference entries selected")
        return 1

    failures = 0
    for entry in selected:
        try:
            failures += fetch(entry, dry_run=args.dry_run)
        except subprocess.CalledProcessError as error:
            print(f"FAIL {entry['slug']}: {error}")
            failures += 1
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
