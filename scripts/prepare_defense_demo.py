"""Prepare the two phone WAVs and the shared-scale figures for the defense."""

import json
from pathlib import Path

import matplotlib
import numpy as np
import soundfile as sf

from voice_separation.dataset import load_verified
from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig, stft, to_mono

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
FILENAMES = ("01-original-mixture.wav", "02-estimated-vocals.wav")


def plot_spectrograms(output: Path) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(6.2, 4.5), sharex=True, layout="constrained")
    reference = None
    for ax, name, title in zip(
        axes, FILENAMES, ("Original mixture", "Estimated vocals"), strict=True
    ):
        audio, rate = sf.read(output / name)
        config = STFTConfig(sample_rate=rate)
        spec = stft(audio, config)
        if reference is None:
            reference = spec.magnitude.max()
        freq = config.transform().f
        visible = freq <= 4050
        db = 20 * np.log10(np.maximum(spec.magnitude[visible] / reference, 1e-3))
        mesh = ax.pcolormesh(
            30 + spec.times,
            freq[visible] / 1000,
            db,
            shading="nearest",
            vmin=-60,
            vmax=0,
            cmap="inferno",
        )
        ax.set(xlim=(30, 38), ylim=(0, 4), yticks=[0, 2, 4], ylabel="kHz")
        ax.set_title(title, loc="left", fontsize=15)
    axes[-1].set_xlabel("Recording time (s)")
    fig.colorbar(mesh, ax=axes, label="dB re mixture peak", ticks=[-60, -40, -20, 0])
    fig.savefig(ROOT / "slides/assets/demo-055-spectrograms.png", dpi=150)
    plt.close(fig)


def main() -> None:
    manifest = json.loads((ROOT / "data/manifests/dsd100subset.json").read_text(encoding="utf-8"))
    track = next(t for t in manifest["tracks"] if t["id"] == "055" and t["split"] == "validation")
    rate, samples = load_verified(ROOT / manifest["extracted_root"], track["mixture"])
    if samples.dtype != np.int16 or len(samples) < 38 * rate:
        raise ValueError("Expected the verified PCM16 mixture to cover 30-38 s")
    mixture = to_mono(samples[30 * rate : 38 * rate]) / 32768
    config = PipelineConfig(stft=STFTConfig(sample_rate=rate), input_normalization="rms")
    result = separate(mixture, config=config)
    signals = (mixture, result.vocals)
    peak = max(np.max(np.abs(signal)) for signal in signals)
    gain = min(1.0, (32767 / 32768) / peak)

    output = ROOT / "artifacts/defense-demo-055"
    output.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(12, 2.65), sharey=True, layout="constrained")
    for ax, signal, filename in zip(axes, signals, FILENAMES, strict=True):
        path = output / filename
        sf.write(path, gain * signal, rate, subtype="PCM_16")
        audio, saved_rate = sf.read(path)
        if saved_rate != rate or audio.shape != mixture.shape:
            raise ValueError(f"Unexpected audio format in {path}")
        np.testing.assert_allclose(audio, gain * signal, atol=1 / 32768, rtol=0)
        # Peak envelope of each 10 ms bin, measured on the actual phone files.
        bins = audio.reshape(800, -1)
        edges = np.linspace(30, 38, len(bins) + 1)
        ax.stairs(bins.max(axis=1), edges, baseline=bins.min(axis=1), fill=True, color="#3030F0")
        ax.set(xlim=(30, 38), ylim=(-1, 1), xticks=[30, 32, 34, 36, 38], yticks=[-1, 0, 1])
        ax.set_xlabel("Recording time (s)", fontsize=13)
        ax.tick_params(labelsize=12)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Amplitude", fontsize=13)
    fig.savefig(ROOT / "slides/assets/demo-055-waveforms.png", dpi=150)
    plt.close(fig)
    plot_spectrograms(output)
    print(f"{rate} Hz, {len(mixture)} samples per file, common gain {gain:.8g}")
    print(f"{result.rpca_result.stop_reason}, {len(result.rpca_result.history)} sweeps")


if __name__ == "__main__":
    main()
