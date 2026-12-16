# pyright: reportAttributeAccessIssue=false, reportArgumentType=false
"""Controlled BENCH-01 pipeline benchmark on pinned development/held-out clips.

Uses the current project pipeline and records quality, wall time, SVD time,
iterations, approximate peak memory, numerical diagnostics, and convergence.
The default run follows experiments/EXP-2026-12-16-bench-01/protocol.md and uses
held-out MUSDB18 test clips only; it never selects hyperparameters on test data.
"""

import argparse
import gc
import hashlib
import io
import json
import math
import multiprocessing as mp
import os
import platform
import resource
import subprocess
import tempfile
import time
import traceback
from datetime import UTC, datetime
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import scipy
import soundfile as sf
from scipy.signal import resample_poly

from voice_separation import metrics as metrics_module
from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig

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
ARMS = {
    "base": ("none", "frobenius"),
    "plain_clipped": ("clipped_full", "frobenius"),
    "rms_base": ("none", "rms"),
    "rms_clipped": ("clipped_full", "rms"),
}
PROFILES = {
    "pilot": (22050, 512, 256),
}
EXCLUDED_TEST_TITLES = {"Angels In Amplifiers - I'm Alright"}


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def clean_json(value):
    """Convert NumPy scalars and non-finite floats to JSON-safe values."""
    if isinstance(value, np.generic):
        return clean_json(value.item())
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]
    return value


def write_json(path, data):
    path.write_text(
        json.dumps(clean_json(data), indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def median(values):
    finite = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return float(np.median(finite)) if finite else None


def rss_mb():
    try:
        with Path("/proc/self/status").open(encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return float(line.split()[1]) / 1024.0
    except OSError:
        pass
    return None


def cpu_model():
    try:
        with Path("/proc/cpuinfo").open(encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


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
    return {
        "vocals": stems["vocals"],
        "accompaniment": sum(stems[key] for key in STEMS[1:]),
    }


def select_members(archive, dataset, count):
    names = archive.namelist()
    if dataset == "DSD100":
        candidates = sorted(
            n
            for n in names
            if n.startswith("DSD100subset/Sources/Dev/") and n.endswith("/vocals.wav")
        )
    elif dataset == "MUSDB18":
        candidates = sorted(
            (n for n in names if n.startswith("test/") and n.endswith(".stem.mp4")),
            key=lambda n: hashlib.sha256(f"{SEED}:{n}".encode()).digest(),
        )
        candidates = [
            n for n in candidates if n[len("test/") : -len(".stem.mp4")] not in EXCLUDED_TEST_TITLES
        ]
    else:
        raise ValueError(f"unknown dataset: {dataset}")
    return candidates[:count]


def make_config(arm, profile, max_iterations):
    sr, nfft, hop = profile
    scaling, normalization = ARMS[arm]
    return PipelineConfig(
        stft=STFTConfig(sample_rate=sr, n_fft=nfft, hop_length=hop),
        max_iterations=max_iterations,
        svd_backend="full",
        row_scaling=scaling,
        input_normalization=normalization,
    )


def _instrument_svt():
    """Temporarily wrap the solver SVT entry points to accumulate SVD time."""
    import voice_separation.rpca as rpca_module
    import voice_separation.weighted_rpca as weighted_module

    timer = {"seconds": 0.0, "calls": 0}
    names = ("full_svt", "partial_svt", "randomized_svt")
    originals = {name: getattr(rpca_module, name) for name in names}
    weighted_original = weighted_module.weighted_svt
    originals = {**originals, "weighted_svt": weighted_original}

    def wrapped(function):
        def call(*args, **kwargs):
            started = time.perf_counter()
            try:
                return function(*args, **kwargs)
            finally:
                timer["seconds"] += time.perf_counter() - started
                timer["calls"] += 1

        return call

    for name, function in originals.items():
        if name == "weighted_svt":
            setattr(weighted_module, name, wrapped(function))
        else:
            setattr(rpca_module, name, wrapped(function))
    return timer, originals, rpca_module, weighted_module


def child_run(connection, arm, audio, profile, max_iterations):
    """Run one arm/clip in a fresh child process and send arrays + diagnostics."""
    try:
        gc.collect()
        baseline = rss_mb()
        timer, originals, rpca_module, weighted_module = _instrument_svt()
        try:
            config = make_config(arm, profile, max_iterations)
            started = time.perf_counter()
            result = separate(audio, config=config)
            wall = time.perf_counter() - started
        finally:
            for name in ("full_svt", "partial_svt", "randomized_svt"):
                setattr(rpca_module, name, originals[name])
            weighted_module.weighted_svt = originals["weighted_svt"]
        # ru_maxrss is KiB on Linux; peak includes common interpreter/audio baseline.
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
        final = result.rpca_result.history[-1] if result.rpca_result.history else None
        original_residual = float(
            np.linalg.norm(result.spectrogram.magnitude - result.low_rank - result.sparse)
            / (np.linalg.norm(result.spectrogram.magnitude) or 1.0)
        )
        raw_diag = result.diagnostics
        mask = raw_diag.get("mask", {})
        diagnostics = {
            "seconds": wall,
            "svd_seconds": timer["seconds"],
            "svd_fraction": timer["seconds"] / wall if wall > 0 else None,
            "svd_calls": timer["calls"],
            "iterations": len(result.rpca_result.history),
            "stop_reason": result.stop_reason,
            "converged": bool(result.converged),
            "scaling_factor": float(result.scaling_factor),
            "row_weight_min": float(raw_diag.get("row_weight_min", 1.0)),
            "row_weight_max": float(raw_diag.get("row_weight_max", 1.0)),
            "primal_residual": float(final.primal_residual) if final else 0.0,
            "dual_residual": float(final.dual_residual) if final else 0.0,
            "original_relative_primal": original_residual,
            "effective_rank": int(final.rank) if final else 0,
            "mask": mask,
            "complement_error": float(
                np.linalg.norm(result.vocals + result.accompaniment - audio)
                / (np.linalg.norm(audio) or 1.0)
            ),
            "baseline_rss_mb": baseline,
            "peak_rss_mb": peak,
            "peak_rss_delta_mb": max(0.0, peak - baseline) if baseline is not None else None,
        }
        connection.send(
            {
                "ok": True,
                "diagnostics": diagnostics,
                "vocals": result.vocals,
                "accompaniment": result.accompaniment,
            }
        )
    except (
        ValueError,
        TypeError,
        RuntimeError,
        OSError,
        MemoryError,
        ImportError,
        np.linalg.LinAlgError,
    ) as error:  # pragma: no cover - parent surfaces the error
        connection.send(
            {
                "ok": False,
                "error": f"{type(error).__name__}: {error}",
                "trace": traceback.format_exc(),
            }
        )
    finally:
        connection.close()


def run_arm_isolated(arm, audio, profile, max_iterations):
    context = mp.get_context("fork")
    parent, child = context.Pipe(duplex=False)
    process = context.Process(target=child_run, args=(child, arm, audio, profile, max_iterations))
    process.start()
    child.close()
    try:
        payload = parent.recv()
    except EOFError as error:
        process.join()
        raise RuntimeError(f"benchmark child failed for arm {arm}") from error
    finally:
        parent.close()
    process.join()
    if process.exitcode != 0 and payload.get("ok"):
        payload["ok"] = False
        payload["error"] = f"benchmark child exited with {process.exitcode}"
    if not payload.get("ok"):
        raise RuntimeError(payload.get("error", "benchmark child failed"))
    return payload


def score_clip(refs, estimates, mixture):
    try:
        result = metrics_module.evaluate_track(refs, estimates, mixture, bss=True)
    except (ValueError, RuntimeError, np.linalg.LinAlgError) as error:
        return {"error": f"{type(error).__name__}: {error}"}
    scores = {}
    for target in TARGETS:
        scores[target] = {key: clean_json(value) for key, value in result[target].items()}
    return scores


def aggregate(rows, arms):
    summary = {}
    for arm in arms:
        entries = [row["arms"][arm] for row in rows]
        diagnostics = [entry["diagnostics"] for entry in entries]
        item = {
            "clips": len(entries),
            "converged_count": sum(bool(d["converged"]) for d in diagnostics),
            "cap_hits": sum(d["stop_reason"] == "max_iterations" for d in diagnostics),
            "median_seconds": median(d["seconds"] for d in diagnostics),
            "median_svd_seconds": median(d["svd_seconds"] for d in diagnostics),
            "median_svd_fraction": median(d["svd_fraction"] for d in diagnostics),
            "median_iterations": median(d["iterations"] for d in diagnostics),
            "median_peak_rss_mb": median(d["peak_rss_mb"] for d in diagnostics),
            "median_peak_rss_delta_mb": median(d["peak_rss_delta_mb"] for d in diagnostics),
            "median_original_relative_primal": median(
                d["original_relative_primal"] for d in diagnostics
            ),
            "median_complement_error": median(d["complement_error"] for d in diagnostics),
            "sources": {},
        }
        for target in TARGETS:
            item["sources"][target] = {}
            for metric in ("sdr", "sir", "sar", "nsdr", "si_sdr", "si_sdr_improvement"):
                values = [
                    entry["scores"].get(target, {}).get(metric)
                    if "error" not in entry["scores"]
                    else None
                    for entry in entries
                ]
                item["sources"][target][metric] = median(values)
                deltas = []
                if arm != "base" and "base" in arms:
                    for row in rows:
                        current = row["arms"][arm]["scores"]
                        baseline = row["arms"]["base"]["scores"]
                        if "error" in current or "error" in baseline:
                            continue
                        a = current.get(target, {}).get(metric)
                        b = baseline.get(target, {}).get(metric)
                        if a is not None and b is not None:
                            deltas.append(a - b)
                item["sources"][target][f"paired_{metric}_delta_vs_base"] = (
                    median(deltas) if deltas else None
                )
                if metric == "sdr":
                    item["sources"][target]["paired_sdr_pairs"] = len(deltas)
                    item["sources"][target]["paired_sdr_wins_vs_base"] = sum(
                        delta > 0 for delta in deltas
                    )
        summary[arm] = item
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dataset", choices=("MUSDB18", "DSD100"), default="MUSDB18")
    parser.add_argument("--profile", choices=PROFILES, default="pilot")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=list(ARMS))
    parser.add_argument("--clips", type=int, default=6)
    parser.add_argument("--duration", type=float, default=6.0)
    parser.add_argument("--offset", type=float, default=0.0)
    parser.add_argument("--max-iterations", type=int, default=4000)
    args = parser.parse_args()
    if args.clips < 1:
        parser.error("--clips must be positive")
    if args.duration <= 0:
        parser.error("--duration must be positive")
    if args.offset < 0:
        parser.error("--offset must be nonnegative")
    if args.max_iterations < 1:
        parser.error("--max-iterations must be positive")
    if len(os.sched_getaffinity(0)) != 1:
        parser.error("Run with one pinned CPU core (for example taskset -c 0)")
    required_threads = (
        "OPENBLAS_NUM_THREADS",
        "OMP_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
    )
    if any(os.environ.get(key) != "1" for key in required_threads):
        parser.error("Set BLAS/OMP/MKL/NUMEXPR thread counts to 1")
    out = args.output
    out.mkdir(parents=True, exist_ok=False)
    sr, nfft, hop = PROFILES[args.profile]
    archive_key = "MUSDB18" if args.dataset == "MUSDB18" else "DSD100"
    name, expected_digest = ARCHIVES[archive_key]
    archive_path = ROOT / "data/raw" / name
    actual_digest = digest(archive_path)
    if actual_digest != expected_digest:
        raise ValueError(f"Archive checksum mismatch: {archive_path}")
    with ZipFile(archive_path) as archive:
        members = select_members(archive, args.dataset, args.clips)
    if len(members) < args.clips:
        raise ValueError(f"Only found {len(members)} clips, requested {args.clips}")
    manifest = {
        "experiment": "EXP-2026-12-16-bench-01",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "dirty": bool(git("status", "--porcelain", "--untracked-files=no")),
        "dataset": args.dataset,
        "split": "test" if args.dataset == "MUSDB18" else "Dev",
        "archive": name,
        "archive_sha256": actual_digest,
        "selection_rule": "first N by SHA-256('20261215:' + member), excluding DSD100 Dev/validation title overlap",
        "excluded_test_titles": sorted(EXCLUDED_TEST_TITLES) if args.dataset == "MUSDB18" else [],
        "members": members,
        "profile": args.profile,
        "sample_rate": sr,
        "n_fft": nfft,
        "hop_length": hop,
        "duration_seconds": args.duration,
        "offset_seconds": args.offset,
        "max_iterations": args.max_iterations,
        "arms": {
            arm: {
                "row_scaling": ARMS[arm][0],
                "input_normalization": ARMS[arm][1],
                "svd_backend": "full",
                "mask_kind": "soft",
                "mask_power": 1.0,
                "lambda_scale": 1.0,
                "tolerance": 1e-7,
                "dual_tolerance": 1e-5,
                "rho": 1.6,
            }
            for arm in args.arms
        },
        "metrics": {
            "tool": "voice_separation.metrics.evaluate_track(bss=True)",
            "bss": "mir_eval.separation.bss_eval_sources, whole-signal BSS Eval v3, no permutation",
            "nsdr": "SDR(estimate) - SDR(unprocessed mixture) per source/track",
            "si_sdr": "centered whole-signal SI-SDR; improvement subtracts mixture-as-estimate",
        },
        "timing": {
            "pinned_core": True,
            "threads": {key: os.environ[key] for key in required_threads},
            "fresh_child_process_per_arm_clip": True,
            "one_timed_run_per_arm_clip": True,
            "svd_time": "cumulative wrapped SVT calls during separate()",
            "memory": "child ru_maxrss absolute plus baseline RSS delta; includes shared interpreter/audio baseline",
        },
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "soundfile": sf.__version__,
            "mir_eval": __import__("mir_eval").__version__,
            "platform": platform.platform(),
            "cpu": cpu_model(),
            "logical_cpus": os.cpu_count(),
        },
        "seed": SEED,
    }
    write_json(out / "manifest.json", manifest)
    rows = []
    with ZipFile(archive_path) as archive:
        for index, member in enumerate(members, start=1):
            refs_dict = read_clip(archive, member, args.dataset, args.offset, args.duration, sr)
            refs = {target: refs_dict[target] for target in TARGETS}
            mixture = refs["vocals"] + refs["accompaniment"]
            row = {
                "dataset": args.dataset,
                "member": member,
                "offset_seconds": args.offset,
                "duration_seconds": args.duration,
                "arms": {},
            }
            for arm in args.arms:
                payload = run_arm_isolated(arm, mixture, (sr, nfft, hop), args.max_iterations)
                estimates = {
                    "vocals": payload["vocals"],
                    "accompaniment": payload["accompaniment"],
                }
                scores = score_clip(refs, estimates, mixture)
                row["arms"][arm] = {
                    "scores": scores,
                    "diagnostics": payload["diagnostics"],
                }
                print(
                    f"[{index}/{len(members)}] {member} | {arm} | "
                    f"{payload['diagnostics']['seconds']:.2f}s | "
                    f"{payload['diagnostics']['iterations']} sweeps | "
                    f"{payload['diagnostics']['stop_reason']}",
                    flush=True,
                )
            rows.append(row)
            write_json(out / "per_track.json", rows)
            write_json(out / "summary.json", aggregate(rows, args.arms))
    write_json(out / "per_track.json", rows)
    write_json(out / "summary.json", aggregate(rows, args.arms))
    write_json(
        out / "integrity.json",
        {
            "manifest_sha256": digest(out / "manifest.json"),
            "per_track_sha256": digest(out / "per_track.json"),
            "summary_sha256": digest(out / "summary.json"),
        },
    )


if __name__ == "__main__":
    main()
