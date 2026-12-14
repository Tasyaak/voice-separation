#!/usr/bin/env python3
"""Build the DSD100-subset split manifest (DATA-01).

Reads the extracted archive, records one entry per track with split, file
checksums, sample rate, channels and length, checks that every stem matches
its mixture in rate, channels, length and sample type, and records the
difference between ``mixture.wav`` and ``vocals + bass + drums + other``.

The archive digest is verified only if the archive itself is given
(``--archive``, default ``data/raw/DSD100subset-2024-06-02.zip``); otherwise
the manifest says it was not verified.

    make data-extract            # unzip into data/extracted/
    uv run --locked python scripts/make_manifest.py --output artifacts/dsd100subset.check.json
    git diff --no-index --ignore-cr-at-eol -- data/manifests/dsd100subset.json artifacts/dsd100subset.check.json
"""

import argparse
import json
from pathlib import Path

import numpy as np

from voice_separation.dataset import check_consistent, describe, sha256

STEMS = ("vocals", "bass", "drums", "other")
ACCOMPANIMENT = ("bass", "drums", "other")
# DSD100 "Dev" is our validation split for tuning; "Test" stays held out.
SPLITS = {"Dev": "validation", "Test": "test"}
ARCHIVE = "data/raw/DSD100subset-2024-06-02.zip"
EXPECTED_ARCHIVE_SHA256 = "f2be17816fa9ec2bbe5ba5825e74fe1482b9c08e607c66616dbc6c6f58a6c8d7"


def build(root: Path, archive_sha256: str | None = None) -> dict:
    tracks = []
    for dataset_split, split in SPLITS.items():
        for folder in sorted((root / "Mixtures" / dataset_split).iterdir()):
            if not folder.is_dir():
                continue
            mixture_entry, mixture = describe(folder / "mixture.wav", root)
            stems, total = {}, np.zeros(mixture.shape, dtype=np.int64)
            for stem in STEMS:
                path = root / "Sources" / dataset_split / folder.name / f"{stem}.wav"
                stems[stem], data = describe(path, root)
                check_consistent(mixture_entry, stems[stem])
                total += data.astype(np.int64)
            residual = np.abs(mixture.astype(np.int64) - total)
            tracks.append(
                {
                    "id": folder.name.split(" - ", 1)[0],
                    "name": folder.name,
                    "split": split,
                    "dataset_split": dataset_split,
                    "mixture": mixture_entry,
                    "stems": stems,
                    "accompaniment_stems": list(ACCOMPANIMENT),
                    "mixture_minus_stems_max_abs": int(residual.max()),
                    "mixture_minus_stems_rms": float(np.sqrt(np.mean(residual**2.0))),
                }
            )
    return {
        "dataset": "DSD100subset",
        "archive": ARCHIVE,
        "archive_sha256_expected": EXPECTED_ARCHIVE_SHA256,
        "archive_sha256_verified": archive_sha256 == EXPECTED_ARCHIVE_SHA256
        if archive_sha256 is not None
        else None,
        "archive_sha256_observed": archive_sha256,
        "extracted_root": "data/extracted/DSD100subset",
        "split_policy": (
            "Dev is validation and is the only split used for tuning and smoke runs; "
            "Test is held out for the final frozen configuration."
        ),
        "mixture_policy": (
            "Evaluation uses x = vocals + accompaniment built from the stems, "
            "with accompaniment = bass + drums + other; the stored mixture.wav "
            "differs from the stem sum by the residual recorded per track."
        ),
        "channel_policy": "Average channels to mono after loading (voice_separation.stft.to_mono).",
        "licence": "DSD100 terms; rights deferred to the Mixing Secrets multitrack library.",
        "tracks": tracks,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("data/extracted/DSD100subset"))
    parser.add_argument("--archive", type=Path, default=Path(ARCHIVE))
    parser.add_argument("--output", type=Path, default=Path("data/manifests/dsd100subset.json"))
    args = parser.parse_args()
    observed = sha256(args.archive) if args.archive.is_file() else None
    if observed is not None and observed != EXPECTED_ARCHIVE_SHA256:
        hint = ""
        if args.archive.read_bytes()[:40].startswith(b"version https://git-lfs"):
            hint = " (it is a Git LFS pointer; run `make data-fetch`)"
        raise SystemExit(f"{args.archive}: SHA-256 {observed} is not the frozen digest{hint}")
    manifest = build(args.root, observed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for track in manifest["tracks"]:
        print(
            f"{track['split']:10s} {track['name']:45s} "
            f"{track['mixture']['duration_s']:7.2f}s "
            f"residual max {track['mixture_minus_stems_max_abs']}"
        )
    status = "verified" if observed else "NOT verified (archive not found)"
    print(f"archive digest {status}; wrote {args.output}")


if __name__ == "__main__":
    main()
