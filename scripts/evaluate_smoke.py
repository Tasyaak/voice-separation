#!/usr/bin/env python3
"""Validation-only smoke run of the evaluation harness (EVAL-01, DATA-01).

For every validation track of the DSD100-subset manifest this builds
``x = vocals + accompaniment`` in mono, runs one full-SVD IALM on the STFT
magnitude with default parameters, and scores four estimators with SI-SDR:

* ``mixture``: the input itself for both sources (reference baseline, not a
  guaranteed lower bound);
* ``oracle_irm``: power-2 ratio masks from the true stems (idealized
  reference estimator, not an upper bound on mask-based separation);
* ``rpca_soft``: soft mask, power 1, from the RPCA components;
* ``rpca_binary``: binary mask from the RPCA components.

Every consumed file is checked against the frozen manifest (digest, rate,
channels, frames, sample type) before use; ``--start``/``--duration`` then
select an excerpt, which is recorded. This is an interface smoke test on two
tracks, not a benchmark: no input scaling (PIPE-01), no tuning (TUNE-01), no
test split, no BSS Eval.

    uv run --locked --all-extras python scripts/evaluate_smoke.py
"""

import argparse
import csv
import json
import os
import platform
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import scipy
from scipy.io import wavfile

from voice_separation.dataset import load_verified
from voice_separation.masks import (
    ideal_ratio_masks,
    mask_diagnostics,
    masks_from_components,
    reconstruct,
)
from voice_separation.metrics import evaluate_track, summarize
from voice_separation.rpca import ialm
from voice_separation.stft import STFTConfig, mixture, stft, to_mono

EXP_ID = "EXP-2026-12-14-eval-01-smoke"
CONFIG = STFTConfig(sample_rate=44100, n_fft=2048, hop_length=512, window="hann")
MAX_ITERATIONS = 500


def load(root: Path, entry: dict, excerpt: slice) -> np.ndarray:
    """Verify the file against the manifest, then convert and crop."""
    rate, data = load_verified(root, entry)
    if rate != CONFIG.sample_rate or data.dtype != np.int16:
        raise ValueError(f"{entry['path']}: expected int16 at {CONFIG.sample_rate} Hz")
    return to_mono(data[excerpt].astype(np.float64) / 32768.0)


def git(*args: str) -> str | None:
    try:
        result = subprocess.run(["git", *args], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def write_wav(path: Path, signal: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(signal, -1.0, 1.0)
    wavfile.write(path, CONFIG.sample_rate, (clipped * 32767).astype(np.int16))


def run_track(
    root: Path, track: dict, output: Path, audio: bool, excerpt: slice
) -> tuple[list, dict]:
    stems = {name: load(root, entry, excerpt) for name, entry in track["stems"].items()}
    vocals = stems["vocals"]
    accompaniment = sum(stems[name] for name in track["accompaniment_stems"])
    x = mixture(vocals, accompaniment)
    refs = {"vocals": vocals, "accompaniment": accompaniment}
    spec = stft(x, CONFIG)

    started = time.perf_counter()
    result = ialm(spec.magnitude, max_iterations=MAX_ITERATIONS)
    rpca_seconds = time.perf_counter() - started
    # A zero mixture has rank and support zero, with no sweep residuals to report.
    last = None if result.stop_reason == "zero_input" else result.history[-1]

    masks = {
        "oracle_irm": ideal_ratio_masks(
            stft(vocals, CONFIG).magnitude, stft(accompaniment, CONFIG).magnitude, power=2.0
        ),
        "rpca_soft": masks_from_components(result.low_rank, result.sparse, power=1.0),
        "rpca_binary": masks_from_components(result.low_rank, result.sparse, kind="binary"),
    }
    estimates = {"mixture": {"vocals": x, "accompaniment": x}}
    diagnostics = {}
    for method, mask in masks.items():
        separation = reconstruct(spec, mask)
        estimates[method] = {
            "vocals": separation.vocals,
            "accompaniment": separation.accompaniment,
        }
        diagnostics[method] = mask_diagnostics(mask)

    rows = []
    for method, estimate in estimates.items():
        scores = evaluate_track(refs, estimate, x)
        for source, values in scores.items():
            rows.append(
                {
                    "track": track["name"],
                    "split": track["split"],
                    "method": method,
                    "source": source,
                    "si_sdr_db": round(values["si_sdr"], 4),
                    "si_sdr_improvement_db": round(values["si_sdr_improvement"], 4),
                }
            )
        if audio and method != "mixture":
            for source, signal in estimate.items():
                write_wav(output / "audio" / track["id"] / f"{method}_{source}.wav", signal)
    if audio:
        write_wav(output / "audio" / track["id"] / "mixture.wav", x)

    info = {
        "track": track["name"],
        "samples": int(x.size),
        "spectrogram_shape": list(spec.magnitude.shape),
        "rpca": {
            "lambda": result.lambda_,
            "stop_reason": result.stop_reason,
            "iterations": len(result.history),
            "final_rank": last.rank if last else 0,
            "sparse_fraction": last.sparse_nnz / spec.complex.size if last else 0.0,
            "primal_residual": last.primal_residual if last else None,
            "dual_residual": last.dual_residual if last else None,
            "seconds": round(rpca_seconds, 2),
        },
        "masks": diagnostics,
    }
    return rows, info


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=Path("data/manifests/dsd100subset.json"))
    parser.add_argument("--root", type=Path, default=Path("data/extracted/DSD100subset"))
    parser.add_argument("--output", type=Path, default=Path("artifacts") / EXP_ID)
    parser.add_argument("--no-audio", action="store_true", help="skip writing WAV estimates")
    parser.add_argument("--start", type=float, default=0.0, help="excerpt start in seconds")
    parser.add_argument("--duration", type=float, default=None, help="excerpt length in seconds")
    args = parser.parse_args()
    first = round(args.start * CONFIG.sample_rate)
    last = None if args.duration is None else first + round(args.duration * CONFIG.sample_rate)
    excerpt = slice(first, last)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    tracks = [t for t in manifest["tracks"] if t["split"] == "validation"]
    rows, infos = [], []
    for track in tracks:
        print(f"running {track['name']}", flush=True)
        track_rows, info = run_track(args.root, track, args.output, not args.no_audio, excerpt)
        rows += track_rows
        infos.append(info)
        print(json.dumps(info["rpca"]), flush=True)

    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    summary = {}
    for method in ("mixture", "oracle_irm", "rpca_soft", "rpca_binary"):
        for source in ("vocals", "accompaniment"):
            values = [
                r["si_sdr_db"] for r in rows if r["method"] == method and r["source"] == source
            ]
            if all(np.isnan(values)):
                summary[f"{method}/{source}"] = {
                    "median_si_sdr_db": None,
                    "n": 0,
                    "undefined": len(values),
                }
                continue
            stats = summarize(values, undefined="omit", resamples=1000, seed=0)
            summary[f"{method}/{source}"] = {
                "median_si_sdr_db": stats.median,
                "n": stats.count,
                "undefined": stats.undefined,
            }
    record = {
        "exp_id": EXP_ID,
        "date": datetime.now(UTC).date().isoformat(),
        "question": "Do the STFT, mask and metric modules run end to end with RPCA-01 on real audio?",
        "dataset_manifest": args.manifest.as_posix(),
        "archive_sha256_expected": manifest["archive_sha256_expected"],
        "archive_sha256_verified_by_manifest": manifest["archive_sha256_verified"],
        "source_files_verified": "every consumed WAV matched its manifest entry",
        "excerpt": {"start_sample": first, "stop_sample": last},
        "split": "validation (DSD100 Dev, 2 tracks)",
        "stft": {
            "sample_rate": CONFIG.sample_rate,
            "n_fft": CONFIG.n_fft,
            "hop_length": CONFIG.hop_length,
            "window": CONFIG.window,
        },
        "rpca": {
            "solver": "ialm (full SVD)",
            "defaults": True,
            "max_iterations": MAX_ITERATIONS,
            "input_scaling": "none; owned by PIPE-01",
        },
        "masks": {"rpca_soft": {"power": 1.0, "epsilon": 1e-12}, "oracle_irm": {"power": 2.0}},
        "metric": "SI-SDR (dB), NumPy implementation; BSS Eval not run",
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
        },
        "machine": {
            "architecture": platform.machine(),
            "processor": platform.processor() or None,
            "logical_cpus": os.cpu_count(),
        },
        "provenance": {
            "commit": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
            "command": " ".join([Path(sys.executable).name, *sys.argv]),
            "environment": "interpreter and packages as listed under software",
        },
        "tracks": infos,
        "summary": summary,
        "limitations": "Two validation tracks; no scaling, tuning, or statistical claim.",
    }
    (args.output / "manifest.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    for key, value in summary.items():
        median = value["median_si_sdr_db"]
        score = "undefined" if median is None else f"{median:8.2f} dB"
        print(f"{key:28s} {score}")


if __name__ == "__main__":
    main()
