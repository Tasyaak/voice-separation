#!/usr/bin/env python3
# pyright: reportMissingImports=false
"""Benchmark and illustrate the opt-in preconditioned pipeline on dev clips.

Requires the project's pinned audio and museval environment. Uses only the
development splits; no test directory is decoded or scored.
"""

import argparse
import hashlib
import io
import json
import os
import platform
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import soundfile as sf
from museval.metrics import bss_eval
from scipy.signal import resample_poly

from voice_separation.dataset import load_verified
from voice_separation.metrics import si_sdr
from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig, stft, to_mono

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261215
SOURCE_SR = 44100
STEMS = ("vocals", "drums", "bass", "other")
TARGETS = ("vocals", "accompaniment")
ARCHIVES = {
    "DSD100": (
        "DSD100subset-2024-06-02.zip",
        "f2be17816fa9ec2bbe5ba5825e74fe1482b9c08e607c66616dbc6c6f58a6c8d7",
    ),
    "MUSDB18": (
        "MUSDB18-7-STEMS.zip",
        "365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3",
    ),
}
VARIANTS = {
    "base": ("none", "frobenius"),
    "plain_clipped": ("clipped_full", "frobenius"),
    "rms_base": ("none", "rms"),
    "rms_clipped": ("clipped_full", "rms"),
}
PROFILES = {
    "native": (44100, 2048, 512),
    "pilot": (22050, 512, 256),
}
BSS = {
    "window": None,
    "hop": None,
    "filters_len": 512,
    "compute_permutation": False,
    "framewise_filters": False,
    "bsseval_sources_version": False,
}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def median(values):
    finite = [v for v in values if v is not None]
    return float(np.median(finite)) if finite else None


def read_clip(archive, member, dataset, offset, duration, target_sr):
    count = round(duration * SOURCE_SR)
    if dataset == "DSD100":
        prefix = member.rsplit("/", 1)[0]
        signals = {}
        for stem in STEMS:
            with sf.SoundFile(io.BytesIO(archive.read(f"{prefix}/{stem}.wav"))) as wav:
                if (wav.samplerate, wav.channels) != (SOURCE_SR, 2):
                    raise ValueError(f"Unexpected WAV format: {member}")
                wav.seek(round(offset * SOURCE_SR))
                signals[stem] = wav.read(count, always_2d=True)
    else:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "clip.stem.mp4"
            path.write_bytes(archive.read(member))
            decoded = {}
            for stem, index in zip(STEMS, (4, 1, 2, 3), strict=True):
                raw = subprocess.check_output(
                    [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-i",
                        str(path),
                        "-map",
                        f"0:a:{index}",
                        "-f",
                        "f64le",
                        "-",
                    ]
                )
                decoded[stem] = np.frombuffer(raw, dtype="<f8").reshape(-1, 2)
            first = round(offset * SOURCE_SR)
            signals = {stem: value[first : first + count] for stem, value in decoded.items()}
    if any(x.shape != (count, 2) or not np.isfinite(x).all() for x in signals.values()):
        raise ValueError(f"Incomplete or invalid clip: {member}")
    stems = {key: value.mean(axis=1) for key, value in signals.items()}
    if target_sr != SOURCE_SR:
        if SOURCE_SR != 2 * target_sr:
            raise ValueError("Supported benchmark rates are 44100 and 22050")
        stems = {key: resample_poly(value, 1, 2) for key, value in stems.items()}
    return {"vocals": stems["vocals"], "accompaniment": sum(stems[key] for key in STEMS[1:])}


def select_members(archive, dataset, count):
    names = archive.namelist()
    if dataset == "DSD100":
        candidates = sorted(
            n
            for n in names
            if n.startswith("DSD100subset/Sources/Dev/") and n.endswith("/vocals.wav")
        )
    else:
        candidates = sorted(
            (n for n in names if n.startswith("train/") and n.endswith(".stem.mp4")),
            key=lambda n: hashlib.sha256(f"{SEED}:{n}".encode()).digest(),
        )
    return candidates[:count]


def bss_frames(refs, estimates, sr):
    ref = np.stack(refs, axis=0)[..., None]
    est = np.stack(estimates, axis=0)[..., None]
    options = {**BSS, "window": sr, "hop": sr}
    try:
        sdr, _, sir, sar, _ = bss_eval(ref, est, **options)
    except (ValueError, np.linalg.LinAlgError) as error:
        return {"error": f"{type(error).__name__}: {error}"}
    result = {}
    for name, frames in zip(("SDR", "SIR", "SAR"), (sdr, sir, sar), strict=True):
        result[name] = [[float(v) if np.isfinite(v) else None for v in row] for row in frames]
    return result


def score_estimate(refs, estimates, mixture_sdr, sr):
    frames = bss_frames(refs, estimates, sr)
    if "error" in frames:
        return {"error": frames["error"]}, frames
    scores = {}
    for i, target in enumerate(TARGETS):
        values = {key: median(frames[key][i]) for key in ("SDR", "SIR", "SAR")}
        estimate_values = []
        baseline_values = []
        for v, b in zip(frames["SDR"][i], mixture_sdr[i], strict=True):
            if v is not None and b is not None:
                estimate_values.append(float(v))
                baseline_values.append(float(b))
        values["NSDR"] = (
            float(np.median(estimate_values) - np.median(baseline_values))
            if estimate_values
            else None
        )
        value = si_sdr(refs[i], estimates[i])
        values["SI-SDR"] = float(value) if np.isfinite(value) else None
        scores[target] = values
    return scores, frames


def run_variant(audio, refs, mixture_sdr, sr, mode, normalization, max_iterations, profile):
    config = PipelineConfig(
        stft=STFTConfig(sample_rate=sr, n_fft=profile[1], hop_length=profile[2]),
        max_iterations=max_iterations,
        row_scaling=mode,
        input_normalization=normalization,
    )
    start = time.perf_counter()
    result = separate(audio, config=config)
    seconds = time.perf_counter() - start
    estimates = [result.vocals, result.accompaniment]
    scores, frames = score_estimate(refs, estimates, mixture_sdr, sr)
    final = result.rpca_result.history[-1] if result.rpca_result.history else None
    original_residual = float(
        np.linalg.norm(result.spectrogram.magnitude - result.low_rank - result.sparse)
        / np.linalg.norm(result.spectrogram.magnitude)
    )
    diagnostics = {
        "seconds": seconds,
        "iterations": len(result.rpca_result.history),
        "stop_reason": result.stop_reason,
        "converged": result.converged,
        "scaling_factor": result.scaling_factor,
        "row_weight_min": 1.0 if result.row_weights is None else float(result.row_weights.min()),
        "row_weight_max": 1.0 if result.row_weights is None else float(result.row_weights.max()),
        "primal_residual": final.primal_residual if final else 0.0,
        "dual_residual": final.dual_residual if final else 0.0,
        "original_relative_primal": original_residual,
        "complement_error": float(
            np.linalg.norm(result.vocals + result.accompaniment - audio) / np.linalg.norm(audio)
        ),
    }
    return result, estimates, scores, frames, diagnostics


def summarize(rows, variants):
    summary = {}
    for dataset in sorted({row["dataset"] for row in rows}):
        group = [row for row in rows if row["dataset"] == dataset]
        summary[dataset] = {}
        for name in variants:
            entries = [row["variants"][name] for row in group]
            item = {
                "median_seconds": median(x["diagnostics"]["seconds"] for x in entries),
                "median_iterations": median(x["diagnostics"]["iterations"] for x in entries),
                "cap_hits": sum(not x["diagnostics"]["converged"] for x in entries),
                "sources": {},
            }
            for target in TARGETS:
                item["sources"][target] = {
                    key: median(x["scores"][target][key] for x in entries)
                    for key in ("SDR", "SIR", "SAR", "NSDR", "SI-SDR")
                }
                deltas = (
                    [
                        x["scores"][target]["SDR"]
                        - row["variants"]["base"]["scores"][target]["SDR"]
                        for row, x in zip(group, entries, strict=True)
                        if x["scores"][target]["SDR"] is not None
                        and row["variants"]["base"]["scores"][target]["SDR"] is not None
                    ]
                    if "base" in variants
                    else []
                )
                item["sources"][target]["paired_SDR_delta_vs_base"] = (
                    median(deltas) if deltas else None
                )
            summary[dataset][name] = item
    return summary


def plot_demo(path, audio, sr, profile, outputs, variant_names):
    fig, axes = plt.subplots(len(variant_names) + 1, 2, figsize=(12, 4 * (len(variant_names) + 1)))

    # Use one common dB scale per column so differences are visible but honest.
    def db(image, reference):
        return 20 * np.log10(np.maximum(image, reference * 1e-6) / reference)

    mixture = outputs["base"][0].spectrogram.magnitude
    ref = max(float(mixture.max()), 1e-12)
    image = None
    for column, title in enumerate(("Vocal estimate", "Accompaniment estimate")):
        ax = axes[0, column]
        ax.imshow(db(mixture, ref), origin="lower", aspect="auto", cmap="magma", vmin=-80, vmax=0)
        ax.set_title(f"Mixture magnitude ({title})")
        ax.set_ylabel("frequency bin")
        for row, name in enumerate(variant_names, start=1):
            _, estimates, _, _, _ = outputs[name]
            # Recompute an STFT magnitude of the estimate with the same config.
            estimated_spec = STFTConfig(sample_rate=sr, n_fft=profile[1], hop_length=profile[2])
            estimate_mag = np.abs(stft(estimates[column], estimated_spec).complex)
            ax = axes[row, column]
            image = ax.imshow(
                db(estimate_mag, ref), origin="lower", aspect="auto", cmap="magma", vmin=-80, vmax=0
            )
            ax.set_title(f"{name}: {title}")
            ax.set_ylabel("frequency bin")
            ax.set_xlabel("frame")
    fig.suptitle("RPCA pipeline: base vs preconditioned speed variant (mono dev excerpt)", y=0.998)
    fig.tight_layout()
    assert image is not None
    fig.colorbar(image, ax=axes.ravel().tolist(), shrink=0.6, label="dB relative to mixture peak")
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--profile", choices=PROFILES, default="pilot")
    parser.add_argument("--variants", nargs="+", choices=VARIANTS, default=["base", "rms_clipped"])
    parser.add_argument("--max-iterations", type=int, default=600)
    parser.add_argument("--only-demo", action="store_true")
    parser.add_argument("--only-benchmark", action="store_true")
    parser.add_argument("--demo-start", type=float, default=5.0)
    parser.add_argument("--demo-duration", type=float, default=10.0)
    parser.add_argument("--demo-max-iterations", type=int, default=600)
    args = parser.parse_args()
    if args.only_demo and args.only_benchmark:
        parser.error("--only-demo and --only-benchmark are mutually exclusive")
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("Run with one pinned CPU core (for example taskset -c 0)")
    if any(
        os.environ.get(k) != "1"
        for k in (
            *("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"),
            "NUMEXPR_NUM_THREADS",
        )
    ):
        parser.error("Set BLAS/OMP/MKL/NUMEXPR thread counts to 1")
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    (out / "audio").mkdir()
    sr, nfft, hop = PROFILES[args.profile]
    archive_paths = {}
    for ds, (name, expected) in ARCHIVES.items():
        path = ROOT / "data/raw" / name
        if digest(path) != expected:
            raise ValueError(f"Archive checksum mismatch: {path}")
        archive_paths[ds] = path
    manifest = {
        "timestamp": datetime.now(UTC).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "dirty": bool(git("status", "--porcelain")),
        "profile": args.profile,
        "sample_rate": sr,
        "n_fft": nfft,
        "hop_length": hop,
        "max_iterations": args.max_iterations,
        "demo_max_iterations": args.demo_max_iterations,
        "variants": {
            name: {"row_scaling": VARIANTS[name][0], "input_normalization": VARIANTS[name][1]}
            for name in args.variants
        },
        "dtype": "float64",
        "seed": SEED,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.platform(),
        "threads": {
            key: os.environ[key]
            for key in (
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
                "MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS",
            )
        },
    }
    write_json(out / "manifest.json", manifest)
    rows = []
    if not args.only_demo:
        for ds, count, offset in (("DSD100", 2, 5.0), ("MUSDB18", 4, 0.0)):
            with ZipFile(archive_paths[ds]) as archive:
                for member in select_members(archive, ds, count):
                    refs_dict = read_clip(archive, member, ds, offset, 6.0, sr)
                    refs = [refs_dict[name] for name in TARGETS]
                    audio = refs[0] + refs[1]
                    mix_frames = bss_frames(refs, [audio, audio], sr)
                    if "error" in mix_frames:
                        raise RuntimeError(mix_frames["error"])
                    row = {"dataset": ds, "member": member, "variants": {}}
                    for name in args.variants:
                        mode, norm = VARIANTS[name]
                        result, estimates, scores, frames, diag = run_variant(
                            audio,
                            refs,
                            mix_frames["SDR"],
                            sr,
                            mode,
                            norm,
                            args.max_iterations,
                            (sr, nfft, hop),
                        )
                        row["variants"][name] = {
                            "scores": scores,
                            "frames": frames,
                            "diagnostics": diag,
                        }
                    rows.append(row)
                    write_json(
                        out / "benchmark.json",
                        {
                            "manifest": manifest,
                            "rows": rows,
                            "summary": summarize(rows, args.variants),
                        },
                    )
                    print(f"benchmark {ds} {member}", flush=True)
    if not args.only_benchmark:
        demo_rows = None
        if args.profile == "native":
            try:
                demo_rows = json.loads((ROOT / "data/manifests/dsd100subset.json").read_text())
            except (OSError, json.JSONDecodeError) as error:
                raise SystemExit(f"Cannot read DSD100 manifest: {error}") from error
            entry = next(t for t in demo_rows["tracks"] if t["id"] == "055")
            root = ROOT / "data/extracted/DSD100subset"
            rate, vocals = load_verified(root, entry["stems"]["vocals"])
            accompaniment = np.zeros_like(vocals, dtype=np.int64)
            for key in entry["accompaniment_stems"]:
                accompaniment = accompaniment + load_verified(root, entry["stems"][key])[1]
            start = round(args.demo_start * rate)
            end = start + round(args.demo_duration * rate)
            refs = [
                to_mono(vocals[start:end].astype(np.float64) / 32768.0),
                to_mono(accompaniment[start:end].astype(np.float64) / 32768.0),
            ]
            demo_sr, demo_nfft, demo_hop = SOURCE_SR, 2048, 512
            demo_offsets = {
                "member": entry["name"],
                "offset_s": args.demo_start,
                "duration_s": args.demo_duration,
            }
        else:
            with ZipFile(archive_paths["DSD100"]) as archive:
                member = select_members(archive, "DSD100", 1)[0]
                refs_dict = read_clip(
                    archive, member, "DSD100", args.demo_start, args.demo_duration, sr
                )
                refs = [refs_dict[name] for name in TARGETS]
                demo_offsets = {
                    "member": member,
                    "offset_s": args.demo_start,
                    "duration_s": args.demo_duration,
                }
            demo_sr, demo_nfft, demo_hop = sr, nfft, hop
        audio = refs[0] + refs[1]
        mix_frames = bss_frames(refs, [audio, audio], demo_sr)
        demo_outputs = {}
        demo_records = {}
        for name in args.variants:
            mode, norm = VARIANTS[name]
            result, estimates, scores, frames, diag = run_variant(
                audio,
                refs,
                mix_frames["SDR"],
                demo_sr,
                mode,
                norm,
                args.demo_max_iterations,
                (demo_sr, demo_nfft, demo_hop),
            )
            demo_outputs[name] = (result, estimates, scores, frames, diag)
            demo_records[name] = {"scores": scores, "diagnostics": diag, "frames": frames}
            sf.write(out / "audio" / f"{name}_vocals.wav", estimates[0], demo_sr, subtype="FLOAT")
            sf.write(
                out / "audio" / f"{name}_accompaniment.wav", estimates[1], demo_sr, subtype="FLOAT"
            )
        sf.write(out / "audio" / "mixture.wav", audio, demo_sr, subtype="FLOAT")
        sf.write(out / "audio" / "reference_vocals.wav", refs[0], demo_sr, subtype="FLOAT")
        sf.write(out / "audio" / "reference_accompaniment.wav", refs[1], demo_sr, subtype="FLOAT")
        write_json(
            out / "demo.json",
            {
                "info": demo_offsets,
                "sample_rate": demo_sr,
                "n_fft": demo_nfft,
                "hop_length": demo_hop,
                "variants": demo_records,
            },
        )
        plot_demo(
            out / "spectrograms.png",
            audio,
            demo_sr,
            (demo_sr, demo_nfft, demo_hop),
            demo_outputs,
            args.variants,
        )
        print("demo written", flush=True)
    write_json(
        out / "integrity.json",
        {
            "benchmark_sha256": digest(out / "benchmark.json")
            if (out / "benchmark.json").exists()
            else None,
            "demo_sha256": digest(out / "demo.json") if (out / "demo.json").exists() else None,
        },
    )


if __name__ == "__main__":
    main()
