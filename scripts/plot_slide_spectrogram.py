#!/usr/bin/env python3
"""Render the four-panel spectrogram figure used on the defense slides.

Panels for an 8 s excerpt of validation track 055: mixture magnitude, true
vocal magnitude, RPCA sparse part, and the soft vocal mask. The figure is an
illustration: IALM runs on the Frobenius-normalized magnitude of the excerpt
with a fixed sweep budget, not the full-track run reported in the results
table.

Usage (from the repository root, after ``make data``)::

    uv run --no-sync python scripts/plot_slide_spectrogram.py \
        --output slides/assets/spectrogram-055.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from voice_separation.dataset import load_verified
from voice_separation.masks import masks_from_components
from voice_separation.rpca import ialm
from voice_separation.stft import STFTConfig, mixture, stft, to_mono

RAMP = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=ROOT / "data/manifests/dsd100subset.json")
    parser.add_argument("--track", default="055")
    parser.add_argument("--start-seconds", type=float, default=30.0)
    parser.add_argument("--duration-seconds", type=float, default=8.0)
    parser.add_argument("--max-iterations", type=int, default=1000)
    parser.add_argument("--max-frequency-hz", type=float, default=4000.0)
    parser.add_argument("--output", type=Path, default=ROOT / "slides/assets/spectrogram-055.png")
    args = parser.parse_args()

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    data_root = ROOT / manifest["extracted_root"]
    track = next(t for t in manifest["tracks"] if t["id"] == args.track)

    stems = {}
    rate = None
    for name, entry in track["stems"].items():
        rate, samples = load_verified(data_root, entry)
        start = int(args.start_seconds * rate)
        stop = start + int(args.duration_seconds * rate)
        stems[name] = to_mono(samples[start:stop].astype(float) / 32768.0)

    vocals = stems["vocals"]
    accompaniment = stems["bass"] + stems["drums"] + stems["other"]
    config = STFTConfig()
    mix_spec = stft(mixture(vocals, accompaniment), config)
    vocal_spec = stft(vocals, config)

    magnitude = mix_spec.magnitude
    scale = np.linalg.norm(magnitude)
    result = ialm(magnitude / scale, max_iterations=args.max_iterations)
    low_rank, sparse = result.low_rank * scale, result.sparse * scale
    vocal_mask = masks_from_components(low_rank, sparse).vocal
    print(
        f"rank {result.history[-1].rank}, stop {result.stop_reason}, sweeps {len(result.history)}"
    )

    bins = int(args.max_frequency_hz * config.n_fft / rate)
    extent = [0.0, args.duration_seconds, 0.0, args.max_frequency_hz / 1000.0]

    def decibels(values: np.ndarray) -> np.ndarray:
        return 20.0 * np.log10(np.abs(values[:bins]) + 1e-6)

    top = decibels(magnitude).max()
    panels = [
        (decibels(magnitude), "Mixture  |X|", (top - 70, top)),
        (decibels(vocal_spec.magnitude), "True vocals  |V|  (reference)", (top - 70, top)),
        (decibels(sparse), "RPCA sparse part  |S|", (top - 70, top)),
        (vocal_mask[:bins], "Soft vocal mask  W", (0.0, 1.0)),
    ]

    cmap = LinearSegmentedColormap.from_list("blue", RAMP)
    plt.rcParams.update(
        {"font.size": 11, "axes.edgecolor": "#666666", "axes.labelcolor": "#191919"}
    )
    fig, axes = plt.subplots(2, 2, figsize=(11, 5.6), sharex=True, sharey=True)
    for ax, (image, title, (low, high)) in zip(axes.ravel(), panels, strict=True):
        shown = ax.imshow(
            image,
            origin="lower",
            aspect="auto",
            extent=extent,
            cmap=cmap,
            vmin=low,
            vmax=high,
            interpolation="nearest",
        )
        ax.set_title(title, fontsize=12, loc="left")
        bar = fig.colorbar(shown, ax=ax, pad=0.01, fraction=0.04)
        bar.set_label("share" if high == 1.0 else "dB")
        bar.outline.set_visible(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
    end = args.start_seconds + args.duration_seconds
    for ax in axes[1]:
        ax.set_xlabel(f"time, s (track {args.track}, {args.start_seconds:g}-{end:g} s)")
    for ax in axes[:, 0]:
        ax.set_ylabel("frequency, kHz")
    fig.tight_layout()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=200)


if __name__ == "__main__":
    main()
