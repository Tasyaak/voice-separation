#!/usr/bin/env python3
"""Generate a local listening demo from the DSD100 subset.

Writes 10 s mixture/reference/RPCA clips and a spectrogram figure under the
Git-ignored artifacts/samples/ directory. The output is for listening checks,
not a benchmark. Do not redistribute the source audio.
"""

import json
import time
from pathlib import Path

import librosa
import matplotlib
import numpy as np
import soundfile as sf

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import museval

ROOT = Path(__file__).resolve().parents[1] / "data/extracted/DSD100subset/DSD100subset"
OUT = Path(__file__).resolve().parents[1] / "artifacts/samples"
OUT.mkdir(parents=True, exist_ok=True)

track = "005 - Angela Thomas Wade - Milk Cow Blues"
split = "Test"
src = ROOT / "Sources" / split / track
mix_path = ROOT / "Mixtures" / split / track / "mixture.wav"

mix, sr = sf.read(mix_path, always_2d=True)
voc, _ = sf.read(src / "vocals.wav", always_2d=True)
acc = np.zeros_like(mix)
for stem in ("bass", "drums", "other"):
    acc += sf.read(src / f"{stem}.wav", always_2d=True)[0]

start, dur = 5.0, 10.0
a, b = int(start * sr), int((start + dur) * sr)
clips = {"mixture": mix[a:b], "vocals_ref": voc[a:b], "accompaniment_ref": acc[a:b]}
for name, clip in clips.items():
    sf.write(OUT / f"dsd005_{name}_10s.wav", clip, sr)

mono = clips["mixture"].mean(axis=1)
n_fft, hop = 1024, 256
spec = librosa.stft(mono, n_fft=n_fft, hop_length=hop, window="hann", center=True)
mag = np.abs(spec)

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from voice_separation.rpca import ialm

t0 = time.perf_counter()
res = ialm(mag, max_iterations=300)
dt = time.perf_counter() - t0
L = np.maximum(res.low_rank, 0.0)
S = np.maximum(res.sparse, 0.0)
denom = L + S + 1e-12
v_mask = S / denom
a_mask = L / denom
phase = spec / (mag + 1e-12)
v_spec = v_mask * mag * phase
a_spec = a_mask * mag * phase
v_est = librosa.istft(v_spec, hop_length=hop, length=mono.size, window="hann", center=True)
a_est = librosa.istft(a_spec, hop_length=hop, length=mono.size, window="hann", center=True)
sf.write(OUT / "dsd005_rpca_vocals_10s.wav", v_est, sr)
sf.write(OUT / "dsd005_rpca_accompaniment_10s.wav", a_est, sr)

# Reference metrics (mono, one channel).
refs = np.stack(
    [clips["vocals_ref"].mean(axis=1), clips["accompaniment_ref"].mean(axis=1)], axis=0
)[:, :, None]
ests = np.stack([v_est, a_est], axis=0)[:, :, None]
sdr, isr, sir, sar, _ = museval.metrics.bss_eval(
    refs, ests, compute_permutation=False, framewise_filters=True
)
metrics = {
    "track": track,
    "split": split,
    "sr": sr,
    "excerpt_start_s": start,
    "excerpt_duration_s": dur,
    "rpca_stop_reason": res.stop_reason,
    "rpca_sweeps": len(res.history),
    "rpca_seconds": round(dt, 2),
    "rpca_final_rank": res.history[-1].rank,
    "primal_residual": res.history[-1].primal_residual,
    "dual_residual": res.history[-1].dual_residual,
    "sdrs": {name: float(np.mean(sdr[i])) for i, name in enumerate(["vocals", "accompaniment"])},
    "sirs": {name: float(np.mean(sir[i])) for i, name in enumerate(["vocals", "accompaniment"])},
    "sars": {name: float(np.mean(sar[i])) for i, name in enumerate(["vocals", "accompaniment"])},
}
(OUT / "dsd005_metrics.json").write_text(json.dumps(metrics, indent=2))

fig, axes = plt.subplots(2, 2, figsize=(11, 6), sharex=True, sharey=True)
panels = [
    ("Mixture", mag),
    ("RPCA low-rank (accompaniment)", L),
    ("RPCA sparse (vocals)", S),
    ("Vocal mask", v_mask),
]
for ax, (title, data) in zip(axes.ravel(), panels):
    ax.imshow(
        librosa.amplitude_to_db(data + 1e-9, ref=np.max),
        origin="lower",
        aspect="auto",
        cmap="magma",
    )
    ax.set_title(title)
    ax.set_xlabel("frames")
    ax.set_ylabel("bins")
fig.suptitle(f"{track} — 10 s excerpt, 1024/256 STFT")
fig.tight_layout()
fig.savefig(OUT / "dsd005_rpca_spectrograms.png", dpi=130)

print(json.dumps(metrics, indent=2))
print("wrote", OUT)
