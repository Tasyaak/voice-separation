"""Fixed SVD-01 operator, IALM and timing controls. Run from the repository root."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
import scipy
from numpy.linalg import norm
from scipy.sparse.linalg import svds
from validate_rpca import ROOT, SETTINGS, Case, git, planted_pair, write_csv

from voice_separation import rpca
from voice_separation.svd import full_svt, partial_svt

EXP_ID = "EXP-2026-12-14-svd-01"
AGREEMENT = 1e-10  # Frobenius error in units of the input norm
OUTER_SETTINGS = dict(SETTINGS, max_iterations=100, dual_tolerance=1e-5)


def rotated(shape, spectrum, seed):
    rng = np.random.default_rng(seed)
    u, _ = np.linalg.qr(rng.standard_normal((shape[0], len(spectrum))))
    v, _ = np.linalg.qr(rng.standard_normal((shape[1], len(spectrum))))
    return (u * spectrum) @ v.T


def checksum(a):
    return hashlib.sha256(a.astype("<f8", copy=False).tobytes()).hexdigest()


def operator_cases():
    gap = rotated((32, 48), [12, 5, 3, 0.8, 0.4, 0.2], 31)
    yield "gap", gap, 1.0, 3
    yield "transpose", gap.T, 1.0, 3
    yield "gap-under", gap, 1.0, 2
    yield "slow-tail", rotated((32, 48), 8 / np.sqrt(np.arange(1, 33)), 32), 2.0, 5
    yield "repeated-at-cap", rotated((24, 32), [7, 4, 4, 4, 0.2, 0.1], 33), 1.0, 2
    yield "threshold-ulp", np.diag([5, 3, np.nextafter(1.0, 2.0), 0.5, 0.2, 0.1]), 1.0, 2
    yield "ill-conditioned", rotated((32, 24), np.geomspace(1.0, 1e-12, 24), 34), 1e-8, 16
    yield "zero-threshold", gap, 0.0, 3
    yield "all-discarded", gap, 14.0, 2
    yield "last-guard", np.diag([6.0, 4.0, 2.0]), 1.0, 2
    yield "all-modes", np.array([[2.0, -3.0, 5.0]]), 0.0, 1
    yield "silence", np.zeros((8, 11)), 0.0, 3


def measure_operator(case, a, tau, cap):
    spectrum = np.linalg.svd(a, compute_uv=False)
    full = full_svt(a, tau)
    partial = partial_svt(a, tau, target_rank=cap)
    raw = partial_svt(a, 0.0, target_rank=cap)
    raw_values = np.zeros(cap)
    raw_values[: raw.singular_values.size] = raw.singular_values
    scale = norm(a) or 1.0
    rank_error = norm(a - raw.matrix) / scale
    svt_error = norm(full.matrix - partial.matrix) / scale
    best_tail = norm(spectrum[cap:]) / scale
    shrunk_tail = norm(np.maximum(spectrum[cap:] - tau, 0)) / scale
    return dict(
        case=case,
        m=a.shape[0],
        n=a.shape[1],
        input_sha256=checksum(a),
        **asdict(partial.diagnostics),
        retained=partial.singular_values.size,
        full_retained=full.singular_values.size,
        full_guard=spectrum[cap] if cap < len(spectrum) else None,
        top_value_error=norm(raw_values - spectrum[:cap]) / scale,
        rank_error=rank_error,
        best_rank_error=best_tail,
        svt_error=svt_error,
        ideal_svt_error=shrunk_tail,
        agrees_with_full=bool(svt_error <= AGREEMENT),
    )


def repeated_leading_block():
    """Replay the guard-only measurement beside the current public backend."""
    a = np.diag(np.r_[np.full(10, 10.0), np.linspace(1.0, 0.1, 14)])
    tau = 2.0
    full = full_svt(a, tau)
    rows = []
    for cap in (8, 10, 11):
        v0 = np.random.default_rng(0).standard_normal(24)
        u, s, vt = svds(a / 10, k=cap + 1, v0=v0, solver="arpack", which="LM", tol=0)
        order = np.argsort(s)[::-1]
        u, s, vt = u[:, order], 10 * s[order], vt[order]
        shrunk = np.maximum(s[:cap] - tau, 0)
        raw_output = (u[:, :cap] * shrunk) @ vt[:cap]
        step = partial_svt(a, tau, target_rank=cap)
        rows.append(
            dict(
                input_sha256=checksum(a),
                **asdict(step.diagnostics),
                raw_guard=s[-1],
                raw_retained=np.count_nonzero(shrunk),
                raw_triplet_residual=max(norm(a @ vt.T - u * s), norm(a.T @ u - vt.T * s)) / s[0],
                raw_orthogonality=max(
                    norm(u.T @ u - np.eye(cap + 1)), norm(vt @ vt.T - np.eye(cap + 1))
                ),
                full_guard=a[cap, cap],
                full_retained=full.singular_values.size,
                retained=step.singular_values.size,
                raw_abs_svt_error=norm(raw_output - full.matrix),
                abs_svt_error=norm(step.matrix - full.matrix),
                ideal_abs_svt_error=8 * np.sqrt(max(10 - cap, 0)),
            )
        )
    return rows


def paired_partial_run(case, a, cap):
    local = []

    def measured_svt(matrix, threshold, *, target_rank):
        # Observe the actual partial trajectory without duplicating IALM's update equations.
        step = partial_svt(matrix, threshold, target_rank=target_rank)
        reference = full_svt(matrix, threshold)
        local.append(
            dict(
                case=case,
                sweep=len(local) + 1,
                **asdict(step.diagnostics),
                retained=step.singular_values.size,
                full_retained=reference.singular_values.size,
                same_input_svt_error=norm(step.matrix - reference.matrix) / norm(matrix),
            )
        )
        return step

    with patch.object(rpca, "partial_svt", measured_svt):
        result = rpca.ialm(a, svd_backend="partial", target_rank=cap, **OUTER_SETTINGS)
    return result, local


def measure_outer(case, low, sparse, caps):
    a = low + sparse
    scale = norm(a)
    full = rpca.ialm(a, **OUTER_SETTINGS)
    rows, trace = [], []
    for cap in (None, *caps):
        result, local = (full, []) if cap is None else paired_partial_run(case, a, cap)
        for index, record in enumerate(local):
            sweep = result.history[index]
            matched = full.history[index] if index < len(full.history) else None
            record.update(mu=sweep.mu, primal=sweep.primal_residual, dual=sweep.dual_residual)
            record.update(
                full_run_rank=matched.rank if matched else None,
                full_run_mu=matched.mu if matched else None,
                full_run_primal=matched.primal_residual if matched else None,
                full_run_dual=matched.dual_residual if matched else None,
            )
        trace.extend(local)
        bad = [r for r in local if r["coverage"] in ("insufficient", "uncertain")]
        last = result.history[-1]
        rows.append(
            {
                "case": case,
                "m": a.shape[0],
                "n": a.shape[1],
                "input_sha256": checksum(a),
                "target_rank": cap,
                "stop": result.stop_reason,
                "sweeps": len(result.history),
                "primal": norm(a - result.low_rank - result.sparse) / scale,
                "dual": last.dual_residual,
                "first_flag": bad[0]["sweep"] if bad else None,
                "flagged": len(bad),
                "insufficient_sweeps": sum(r["coverage"] == "insufficient" for r in bad),
                "uncertain_sweeps": sum(r["coverage"] == "uncertain" for r in bad),
                "dense_retries": sum(r["method"] == "dense_retry" for r in local),
                "first_svt_difference": next(
                    (r["sweep"] for r in local if r["same_input_svt_error"] > AGREEMENT), None
                ),
                "max_same_input_svt_error": max(
                    (r["same_input_svt_error"] for r in local), default=None
                ),
                "final_rank": last.rank,
                "low_vs_full": norm(result.low_rank - full.low_rank) / scale,
                "sparse_vs_full": norm(result.sparse - full.sparse) / scale,
                "low_vs_truth": norm(result.low_rank - low) / norm(low),
                "sparse_vs_truth": norm(result.sparse - sparse) / norm(sparse)
                if np.any(sparse)
                else None,
                "sparse_absolute_error": norm(result.sparse - sparse),
                "feasible_cost": norm(result.low_rank, "nuc")
                + result.lambda_ * np.abs(a - result.low_rank).sum(),
            }
        )
    return rows, trace


def time_operators():
    rows = []
    for shape in ((48, 64), (320, 512)):
        a = rotated(shape, [12, 9, 7, 5, 3, 2, 0.7, 0.4, 0.2, 0.1], 35)
        reference = full_svt(a, 1.0).matrix
        for repeat in range(6):  # first pair warms both paths
            for name in ("full", "partial") if repeat % 2 == 0 else ("partial", "full"):
                start = perf_counter()
                step = full_svt(a, 1.0) if name == "full" else partial_svt(a, 1.0, target_rank=6)
                seconds = perf_counter() - start
                error = norm(step.matrix - reference) / norm(a)
                if repeat:
                    rows.append(
                        {
                            "m": shape[0],
                            "n": shape[1],
                            "seed": 35,
                            "threshold": 1,
                            "repeat": repeat,
                            "backend": name,
                            "method": step.diagnostics.method if name == "partial" else "dense",
                            "target_rank": 6 if name == "partial" else None,
                            "seconds": seconds,
                            "svt_error": error,
                            "input_sha256": checksum(a),
                        }
                    )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts") / EXP_ID)
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    start = perf_counter()
    operators = [measure_operator(*case) for case in operator_cases()]
    low, sparse = planted_pair(Case("random-17"))
    outer, trace = measure_outer("random-17", low, sparse, (3, 2))
    blocks = np.zeros((16, 16))
    blocks[:8, :8], blocks[8:, 8:] = 4, 0.5
    rows, steps = measure_outer("two-blocks", blocks, np.zeros_like(blocks), (2, 1))
    outer.extend(rows)
    trace.extend(steps)
    timings = time_operators()
    tables = {
        "operator.csv": operators,
        "multiplicity.csv": repeated_leading_block(),
        "outer.csv": outer,
        "sweeps.csv": trace,
        "timing.csv": timings,
    }
    for filename, rows in tables.items():
        write_csv(out / filename, rows)
    cpu = platform.processor() or platform.machine()
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    sources = [
        "scripts/validate_partial_svt.py",
        "scripts/validate_rpca.py",
        "src/voice_separation/svd.py",
        "src/voice_separation/rpca.py",
        "src/voice_separation/_validation.py",
        "uv.lock",
    ]
    manifest = {
        "experiment": EXP_ID,
        "owner": "O",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "commit": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "dirty": bool(git("status", "--porcelain")),
        "config": sources[0],
        "command": subprocess.list2cmdline(["uv", "run", "--no-sync", "python", *sys.argv]),
        "output": out.as_posix(),
        "seconds": perf_counter() - start,
        "dataset": "Synthetic validation only. Unit gain, float64, unnormalized input.",
        "seeds": {"RPCA-02": 17, "rotation_PCG64": [31, 32, 33, 34, 35], "ARPACK_v0_PCG64": 0},
        "arpack": {"which": "LM", "tol": 0, "ncv": None, "maxiter": None},
        "outer_settings": OUTER_SETTINGS,
        "operator_agreement_over_input": AGREEMENT,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "os": platform.platform(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "blas": {
            pkg.__name__: {
                k: v
                for k, v in pkg.show_config(mode="dicts")["Build Dependencies"]["blas"].items()
                if k in ("name", "version", "openblas configuration")
            }
            for pkg in (np, scipy)
        },
        "threads": {
            k: os.environ.get(k)
            for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")
        },
        "source_sha256_lf": {
            p: hashlib.sha256((ROOT / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sources
        },
        "csv_sha256": {p: hashlib.sha256((out / p).read_bytes()).hexdigest() for p in tables},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"{len(operators)} operator cases, 3 multiplicity controls, {len(outer)} IALM runs, "
        f"{len(trace)} paired sweeps and {len(timings)} timings in {out}"
    )


if __name__ == "__main__":
    main()
