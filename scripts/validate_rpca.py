"""Run the fixed RPCA-02 synthetic study. See docs/rpca-02.md for the protocol."""

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import matplotlib
import numpy as np
import scipy
from matplotlib.figure import Figure
from numpy.linalg import norm

from voice_separation.rpca import ialm

ROOT = Path(__file__).resolve().parents[1]
EXP_ID = "EXP-2026-12-13-rpca-02"
RECOVERY_TOL = 1e-4
SETTINGS = {"lambda_scale": 1.0, "rho": 1.6, "tolerance": 1e-7, "mu": None}


@dataclass(frozen=True)
class Case:
    name: str
    seed: int = 17
    structure: str = "random"
    gain: float = 1.0
    max_iterations: int = 5000
    dual_tolerance: float = 1e-5


CASES = (
    *(Case(f"random-{seed}", seed) for seed in (17, 18, 19)),
    Case("spike", structure="spike"),
    Case("columns", structure="columns"),
    Case("budget-5", max_iterations=5),
    Case("small-gain", gain=1e-6),
    Case("large-gain", gain=1e6),
    Case("gain-control", gain=1e6, dual_tolerance=1e-11),
)


def planted_pair(case):
    rng = np.random.Generator(np.random.PCG64(case.seed))
    u, _ = np.linalg.qr(rng.standard_normal((48, 3)))
    v, _ = np.linalg.qr(rng.standard_normal((64, 3)))
    low = (u * [16, 8, 4]) @ v.T
    sparse = np.zeros_like(low)
    support = rng.choice(low.size, 96, replace=False)
    sparse.flat[support] = rng.choice([-2.0, 2.0], size=96)
    if case.structure == "spike":
        low.fill(0)
        low[0, 0] = 16
    elif case.structure == "columns":
        sparse.fill(0)
        sparse[:, :2] = 2
    return low, sparse


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run_case(case, out):
    low, sparse = planted_pair(case)
    # Form the original sum first so the gain experiment always receives c*M.
    matrix = case.gain * (low + sparse)
    low *= case.gain
    sparse *= case.gain
    start = perf_counter()
    result = ialm(
        matrix, **SETTINGS, max_iterations=case.max_iterations, dual_tolerance=case.dual_tolerance
    )
    elapsed = perf_counter() - start
    last = result.history[-1]
    primal = norm(matrix - result.low_rank - result.sparse) / norm(matrix)
    low_error = norm(result.low_rank - low) / norm(low)
    sparse_error = norm(result.sparse - sparse) / norm(sparse)
    trace = [
        dict(case=case.name, sweep=k, **asdict(step))
        for k, step in enumerate(result.history, start=1)
    ]
    sigma = np.linalg.svd(result.low_rank, compute_uv=False)
    np.savez_compressed(
        out / f"{case.name}.npz",
        M=matrix,
        L0=low,
        S0=sparse,
        L=result.low_rank,
        S=result.sparse,
        sigma_L=sigma,
    )
    # Use an exactly feasible comparison pair in the mathematical model.
    cost = sigma.sum() + result.lambda_ * np.abs(matrix - result.low_rank).sum()
    planted_cost = norm(low, "nuc") + result.lambda_ * np.abs(sparse).sum()
    metrics = dict(
        **asdict(case),
        lambda_=result.lambda_,
        input_fro=norm(matrix),
        input_sha256=hashlib.sha256(matrix.astype("<f8").tobytes()).hexdigest(),
        stop=result.stop_reason,
        sweeps=len(trace),
        first_feasible=next(
            (r["sweep"] for r in trace if r["primal_residual"] < SETTINGS["tolerance"]), None
        ),
        penalty_increases=sum(b.mu > a.mu for a, b in zip(result.history, result.history[1:])),
        primal=primal,
        dual=last.dual_residual,
        feasible=primal < SETTINGS["tolerance"],
        low_error=low_error,
        sparse_error=sparse_error,
        recovered=max(low_error, sparse_error) < RECOVERY_TOL,
        rank=last.rank,
        peak_rank=max(step.rank for step in result.history),
        feasible_cost_over_planted=cost / planted_cost,
    )
    return metrics, trace, elapsed


def plot_results(metrics, traces, path):
    fig = Figure(figsize=(9.8, 4.4), layout="constrained")
    left, right = fig.subplots(1, 2, gridspec_kw={"width_ratios": [1, 1.14]})
    for name, color, label in [
        ("small-gain", "#2166ac", "Gain 1e-6"),
        ("random-17", "#333333", "Gain 1"),
        ("large-gain", "#b64b24", "Gain 1e6"),
    ]:
        rows = [r for r in traces if r["case"] == name]
        left.semilogy(
            [r["sweep"] for r in rows],
            [r["primal_residual"] for r in rows],
            label=label,
            color=color,
        )
        left.plot(rows[-1]["sweep"], rows[-1]["primal_residual"], "o", color=color, ms=4)
    left.axhline(SETTINGS["tolerance"], color="gray", ls="--", label="Feasibility tolerance")
    left.set(
        xlabel="Completed sweep",
        ylabel="Relative reconstruction residual",
        title="Same mixture, fixed stopping tolerances",
    )
    left.legend(fontsize=8)
    y = np.arange(len(metrics))
    right.scatter(
        [m["low_error"] for m in metrics],
        y - 0.12,
        label="Low-rank error",
        color="#2166ac",
        marker="o",
    )
    right.scatter(
        [m["sparse_error"] for m in metrics],
        y + 0.12,
        label="Sparse error",
        color="#b64b24",
        marker="x",
    )
    right.axvline(RECOVERY_TOL, color="gray", ls="--", label="Recovery tolerance")
    right.set(
        yticks=y,
        yticklabels=[m["name"] for m in metrics],
        xscale="log",
        xlabel="Relative Frobenius error",
        title="Recovery against planted components",
    )
    right.invert_yaxis()
    fig.legend(*right.get_legend_handles_labels(), fontsize=8, loc="outside lower right", ncols=3)
    fig.savefig(path, dpi=160)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("artifacts") / EXP_ID)
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    metrics, traces, seconds = [], [], {}
    for case in CASES:
        row, trace, elapsed = run_case(case, out)
        metrics.append(row)
        traces.extend(trace)
        seconds[case.name] = elapsed
    write_csv(out / "metrics.csv", metrics)
    write_csv(out / "history.csv", traces)
    plot_results(metrics, traces, out / "recovery.png")

    cpu = platform.processor() or platform.machine()
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
        ) as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    blas = np.show_config(mode="dicts")["Build Dependencies"]["blas"]
    sources = [
        "scripts/validate_rpca.py",
        "src/voice_separation/rpca.py",
        "src/voice_separation/svd.py",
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
        "output": out.as_posix(),
        "command": subprocess.list2cmdline(
            ["uv", "run", "--no-sync", "python", "scripts/validate_rpca.py", *sys.argv[1:]]
        ),
        "dataset": "Synthetic validation only; 48 x 64; PCG64; no external samples.",
        "dtype": "float64",
        "backend": "full",
        "settings": SETTINGS,
        "recovery_tolerance": RECOVERY_TOL,
        "cases": [asdict(case) for case in CASES],
        "os": platform.platform(),
        "cpu": cpu,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "matplotlib": matplotlib.__version__,
        "blas": blas["name"],
        "blas_version": blas["version"],
        "thread_environment": {
            k: os.environ.get(k)
            for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS")
        },
        "solver_seconds": seconds,
        "source_sha256_lf": {
            p: hashlib.sha256((ROOT / p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for p in sources
        },
        "csv_sha256": {
            f: hashlib.sha256((out / f).read_bytes()).hexdigest()
            for f in ("metrics.csv", "history.csv")
        },
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"{len(metrics)} runs, {len(traces)} sweeps. Results in {out}")


if __name__ == "__main__":
    main()
