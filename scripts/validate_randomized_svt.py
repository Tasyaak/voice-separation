# pyright: reportArgumentType=false, reportAttributeAccessIssue=false
"""RSVD-01 fixed operator, timing, recovery and optional validation-audio controls."""

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import matplotlib
import numpy as np
import scipy
import soundfile as sf
from matplotlib.figure import Figure
from numpy.linalg import norm
from validate_partial_svt import OUTER_SETTINGS, checksum, rotated
from validate_rpca import ROOT, Case, git, planted_pair, write_csv

from voice_separation.rpca import ialm
from voice_separation.svd import full_svt, partial_svt, randomized_svt

EXP_ID = "EXP-2026-12-16-rsvd-01"
THREADS = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")
SEEDS = (0, 1, 2)
SETTINGS = ((0, 0), (8, 0), (8, 1), (8, 2))
BACKENDS = ("full", "partial", "randomized")
SPECTRUM = [12, 9, 7, 5, 3, 2, 0.7, 0.4, 0.2, 0.1]


def options(backend, cap, p=8, q=1, seed=0):
    if backend == "full":
        return {}
    if backend == "partial":
        return {"target_rank": cap}
    return {"target_rank": cap, "oversampling": p, "power_iterations": q, "random_state": seed}


def step(a, tau, backend, config):
    return {"full": full_svt, "partial": partial_svt, "randomized": randomized_svt}[backend](
        a, tau, **config
    )


def cases():
    yield "gap-small", rotated((48, 64), SPECTRUM, 35), 1.0, 6
    slow = rotated((48, 64), 8 / np.sqrt(np.arange(1, 49)), 32)
    yield "slow", slow, 3.05, 8
    yield "slow-under", slow, 3.05, 4
    repeated = np.diag(np.r_[np.full(10, 10.0), np.linspace(1, 0.1, 14)])
    yield "multiplicity-8", repeated, 2.0, 8
    yield "multiplicity-10", repeated, 2.0, 10
    yield "threshold-ulp", np.diag([5, 3, np.nextafter(1.0, 2.0), 0.5, 0.2, 0.1]), 1, 2
    yield "gap-large", rotated((384, 768), SPECTRUM, 35), 1.0, 6


def operator_rows(name, a, tau, cap):
    reference = full_svt(a, tau)
    u, s, vt = np.linalg.svd(a, full_matrices=False)
    best = (u[:, :cap] * s[:cap]) @ vt[:cap]
    variants = [("full", {}), ("partial", options("partial", cap))]
    for p, q in SETTINGS if name == "slow" else [(8, 1)]:
        for seed in SEEDS if name == "slow" else [0]:
            variants.append(("randomized", options("randomized", cap, p, q, seed)))
    for backend, config in variants:
        result = step(a, tau, backend, config)
        raw = best if backend == "full" else step(a, 0, backend, config).matrix
        info = {} if backend == "full" else asdict(result.diagnostics)
        yield {
            "case": name,
            "m": a.shape[0],
            "n": a.shape[1],
            "input_sha256": checksum(a),
            "threshold": tau,
            "backend": backend,
            "comparison_rank": cap,
            "target_rank": config.get("target_rank"),
            "p": config.get("oversampling"),
            "q": config.get("power_iterations"),
            "seed": config.get("random_state"),
            "method": info.get("method", "dense"),
            "coverage": info.get("coverage", "complete"),
            "prox_verified": info.get("prox_accuracy_verified"),
            "rank": result.singular_values.size,
            "full_rank": reference.singular_values.size,
            "svd_error": norm(a - raw) / norm(a),
            "optimal_svd_error": norm(a - best) / norm(a),
            "svt_error": norm(result.matrix - reference.matrix) / norm(reference.matrix),
            "orthogonality": info.get("orthogonality_error"),
            "triplet_residual": info.get("relative_triplet_residual"),
            "sketch_size": info.get("sketch_size"),
            "guard": info.get("guard"),
            "margin": info.get("margin"),
            "range_residual_fro": info.get("range_residual_fro"),
            "omitted_upper": info.get("omitted_upper"),
            "partial_tail_fro_upper": info.get("tail_fro_upper"),
        }


def rounds(repeats):
    # Rotate the first backend, and exclude the warm-up round (index 0).
    for repeat in range(repeats + 1):
        start = repeat % len(BACKENDS)
        for backend in BACKENDS[start:] + BACKENDS[:start]:
            yield repeat, backend


def timing_rows(name, a, tau, cap):
    reference = full_svt(a, tau).matrix
    for repeat, backend in rounds(5):
        config = options(backend, cap)
        start = perf_counter()
        result = step(a, tau, backend, config)
        seconds = perf_counter() - start
        if repeat:
            yield {
                "case": name,
                "input_sha256": checksum(a),
                "repeat": repeat,
                "backend": backend,
                "seconds": seconds,
                "rank": result.singular_values.size,
                "svt_error": norm(result.matrix - reference) / norm(reference),
            }


def outer_rows(name, low, sparse, cap):
    a = low + sparse
    for repeat, backend in rounds(3):
        config = options(backend, cap)
        start = perf_counter()
        result = ialm(a, svd_backend=backend, **config, **OUTER_SETTINGS)
        seconds = perf_counter() - start
        if repeat:
            last = result.history[-1]
            counts = Counter(d.coverage for d in result.svt_history)
            yield {
                "case": name,
                "input_sha256": checksum(a),
                "comparison_rank": cap,
                "target_rank": config.get("target_rank"),
                "backend": backend,
                "repeat": repeat,
                "seconds": seconds,
                "stop": result.stop_reason,
                "converged": result.converged,
                "iterations": len(result.history),
                "rank": last.rank,
                "primal": last.primal_residual,
                "dual": last.dual_residual,
                "low_rel_error": norm(result.low_rank - low) / norm(low),
                "sparse_rel_error": norm(result.sparse - sparse) / norm(sparse)
                if sparse.any()
                else None,
                "sparse_abs_error": norm(result.sparse - sparse),
                "uncertain": counts["uncertain"],
                "insufficient": counts["insufficient"],
                "covered_inaccurate": sum(
                    d.coverage == "estimated_covered" and not d.prox_accuracy_verified
                    for d in result.svt_history
                    if backend == "randomized"
                ),
            }


def plot(out):
    def rows(filename):
        with (out / filename).open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    fig = Figure(figsize=(9, 3.9), layout="constrained")
    left, right = fig.subplots(1, 2)
    slow = [r for r in rows("operator.csv") if r["case"] == "slow" and r["backend"] == "randomized"]
    for seed in SEEDS:
        errors = [float(r["svt_error"]) for r in slow if int(r["seed"]) == seed]
        left.plot(range(len(SETTINGS)), errors, "o-", label=f"Seed {seed}")
    left.set(
        yscale="log",
        xticks=range(len(SETTINGS)),
        xticklabels=[f"{p}, {q}" for p, q in SETTINGS],
        xlabel="Oversampling, power iterations",
        ylabel="Relative SVT error",
        title="Slow decay · rank cap 8",
    )
    left.legend(frameon=False)
    timing = rows("timing.csv")
    x = np.arange(2)
    for i, (backend, color) in enumerate(zip(BACKENDS, ["#405668", "#c07532", "#197b77"])):
        samples = [
            [
                1000 * float(r["seconds"])
                for r in timing
                if r["case"] == case and r["backend"] == backend
            ]
            for case in ("gap-small", "gap-large")
        ]
        med = np.median(samples, axis=1)
        right.bar(
            x + (i - 1) * 0.24,
            med,
            width=0.23,
            label=backend.capitalize(),
            color=color,
            yerr=[med - np.min(samples, axis=1), np.max(samples, axis=1) - med],
            capsize=3,
        )
    right.set(
        yscale="log",
        xticks=x,
        xticklabels=["48 × 64", "384 × 768"],
        ylabel="Median SVT time (ms), min–max",
        title="Rank-ten input · six survivors",
    )
    right.legend(frameon=False)
    fig.savefig(out / "summary.png", dpi=180)


def audio_smoke():
    manifest_path = ROOT / "data/manifests/dsd100subset.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    track = next(t for t in manifest["tracks"] if t["id"] == "055" and t["split"] == "validation")
    path = Path(manifest["extracted_root"]) / track["mixture"]["path"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != track["mixture"]["sha256"]:
        raise ValueError("validation mixture checksum differs from the frozen manifest")
    args = [
        "scripts/separate_audio.py",
        str(path),
        "--start-seconds",
        "2",
        "--duration-seconds",
        "0.5",
        "--svd-backend",
        "randomized",
        "--target-rank",
        "6",
        "--oversampling",
        "8",
        "--power-iterations",
        "1",
        "--random-state",
        "0",
        "--max-iterations",
        "20",
    ]
    with TemporaryDirectory() as dest:
        subprocess.run([sys.executable, *args, "--output-dir", dest], check=True)
        run = json.loads((Path(dest) / "run.json").read_text(encoding="utf-8"))
        mix, rate = sf.read(
            path, start=run["start_frame"], frames=run["processed_samples"], always_2d=True
        )
        waves = [sf.read(Path(dest) / f"{stem}.wav") for stem in ("vocals", "accompaniment")]
        mono = mix.mean(axis=1)
        if not all(
            w.shape == mono.shape and sr == rate and np.isfinite(w).all() for w, sr in waves
        ):
            raise ValueError("invalid separated waveform")
        error = norm(waves[0][0] + waves[1][0] - mono) / norm(mono)
        if not error < 1e-6:
            raise ValueError("FLOAT WAV mixture consistency failed")
    return dict(
        track=track["id"],
        split=track["split"],
        mixture_sha256=digest,
        manifest_sha256=hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        cli_arguments=args,
        wav_sum_relative_error=error,
        **run,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts") / EXP_ID)
    parser.add_argument("--audio-smoke", action="store_true")
    args = parser.parse_args()
    threads = {name: os.environ.get(name) for name in THREADS}
    if set(threads.values()) != {"1"}:
        parser.error(
            "set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1 before launch"
        )
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    started = perf_counter()
    operators, timings, outer = [], [], []
    for case in cases():
        operators.extend(operator_rows(*case))
        if case[0] in ("gap-small", "gap-large"):
            timings.extend(timing_rows(*case))
    low, sparse = planted_pair(Case("random-17"))
    blocks = np.zeros((16, 16))
    blocks[:8, :8], blocks[8:, 8:] = 4, 0.5
    for name, l0, s0, caps in [
        ("random-17", low, sparse, (3, 2)),
        ("two-blocks", blocks, 0 * blocks, (2, 1)),
    ]:
        for cap in caps:
            outer.extend(outer_rows(name, l0, s0, cap))
    tables = {"operator.csv": operators, "timing.csv": timings, "outer.csv": outer}
    for filename, rows in tables.items():
        write_csv(out / filename, rows)
    plot(out)
    outputs = [*tables, "summary.png"]
    if args.audio_smoke:
        (out / "smoke.json").write_text(
            json.dumps(audio_smoke(), indent=2, allow_nan=False) + "\n", encoding="utf-8"
        )
        outputs.append("smoke.json")
    cpu = platform.processor()
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    sources = [
        "uv.lock",
        *(
            f"scripts/{n}.py"
            for n in (
                "validate_randomized_svt",
                "validate_partial_svt",
                "validate_rpca",
                "separate_audio",
            )
        ),
        *(
            f"src/voice_separation/{n}.py"
            for n in ("svd", "rpca", "_validation", "pipeline", "stft", "masks")
        ),
    ]
    manifest = {
        "experiment": EXP_ID,
        "owner": "O",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "dirty": bool(git("status", "--porcelain")),
        "command": subprocess.list2cmdline(["uv", "run", "--no-sync", "python", *sys.argv]),
        "output": out.as_posix(),
        "seconds": perf_counter() - started,
        "dtype": "float64",
        "cpu": cpu,
        "os": platform.platform(),
        "logical_cpus": os.cpu_count(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "matplotlib": matplotlib.__version__,
        "soundfile": sf.__version__,
        "threads": threads,
        "blas": {
            pkg.__name__: {
                k: v
                for k, v in pkg.show_config(mode="dicts")["Build Dependencies"]["blas"].items()
                if k in ("name", "version", "openblas configuration")
            }
            for pkg in (np, scipy)
        },
        "generator": "PCG64 Gaussian",
        "rotation_seeds": [32, 35],
        "planted_seed": 17,
        "arpack_seed": 0,
        "slow_sketch_seeds": SEEDS,
        "slow_p_q": SETTINGS,
        "default_randomized": options("randomized", 6),
        "outer_settings": OUTER_SETTINGS,
        "warmups": 1,
        "timing_repeats": 5,
        "outer_repeats": 3,
        "order": "rotating",
        "source_sha256_lf": {
            p: hashlib.sha256((ROOT / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sources
        },
        "output_sha256": {p: hashlib.sha256((out / p).read_bytes()).hexdigest() for p in outputs},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"{len(operators)} operator rows, {len(timings)} SVT timings, {len(outer)} timed solves in {out}"
    )


if __name__ == "__main__":
    main()
