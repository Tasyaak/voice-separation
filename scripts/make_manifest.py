#!/usr/bin/env python3
"""Build the DSD100-subset split manifest (DATA-01).

Reads the extracted archive, records one entry per track with split, file
checksums, sample rate, channels and length, and checks the additive model
``mixture = vocals + bass + drums + other`` in the stored integer samples.

    unzip -q data/raw/DSD100subset-2024-06-02.zip -d data/extracted
    python scripts/make_manifest.py
"""

import argparse
import hashlib
import json
import warnings
from pathlib import Path

import numpy as np
from scipy.io import wavfile

STEMS = ("vocals", "bass", "drums", "other")
ACCOMPANIMENT = ("bass", "drums", "other")
# DSD100 "Dev" is our validation split for tuning; "Test" stays held out.
SPLITS = {"Dev": "validation", "Test": "test"}
ARCHIVE = "data/raw/DSD100subset-2024-06-02.zip"
ARCHIVE_SHA256 = "f2be17816fa9ec2bbe5ba5825e74fe1482b9c08e607c66616dbc6c6f58a6c8d7"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_wav(path: Path) -> tuple[int, np.ndarray]:
    with warnings.catch_warnings():
        # DSD100 files carry a LIST chunk that SciPy reports and skips.
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        return wavfile.read(path)


def describe(path: Path, root: Path) -> tuple[dict, np.ndarray]:
    rate, data = read_wav(path)
    channels = 1 if data.ndim == 1 else data.shape[1]
    entry = {
        "path": path.relative_to(root).as_posix(),
        "sha256": sha256(path),
        "sample_rate": int(rate),
        "channels": int(channels),
        "frames": int(data.shape[0]),
        "dtype": str(data.dtype),
        "duration_s": round(data.shape[0] / rate, 6),
    }
    return entry, data


def build(root: Path) -> dict:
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
                if data.shape != mixture.shape:
                    raise ValueError(f"{path}: shape {data.shape} != mixture {mixture.shape}")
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
        "archive_sha256": ARCHIVE_SHA256,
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
    parser.add_argument("--output", type=Path, default=Path("data/manifests/dsd100subset.json"))
    args = parser.parse_args()
    manifest = build(args.root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    for track in manifest["tracks"]:
        print(
            f"{track['split']:10s} {track['name']:45s} "
            f"{track['mixture']['duration_s']:7.2f}s "
            f"residual max {track['mixture_minus_stems_max_abs']}"
        )
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
