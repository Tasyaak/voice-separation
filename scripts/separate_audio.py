"""Separate a WAV file into vocal and accompaniment estimates with RPCA."""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig


def _json_compatible(value):
    """Convert NumPy scalars and nested containers to JSON-native values."""
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {str(key): _json_compatible(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_compatible(item) for item in value]
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Separate an audio file with the project's STFT + RPCA pipeline. "
            "The input sample rate is preserved; no resampling is performed."
        )
    )
    parser.add_argument("input", type=Path, help="input audio file, such as input.wav")
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="directory for vocals.wav, accompaniment.wav, and run.json",
    )
    parser.add_argument("--start-seconds", type=float, default=0.0, help="excerpt start time")
    parser.add_argument("--duration-seconds", type=float, help="optional excerpt duration")
    parser.add_argument("--n-fft", type=int, default=2048)
    parser.add_argument("--hop-length", type=int, default=512)
    parser.add_argument("--lambda-scale", type=float, default=1.0)
    parser.add_argument("--tolerance", type=float, default=1e-7)
    parser.add_argument("--dual-tolerance", type=float, default=1e-5)
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=5000,
        help="maximum IALM iterations; full SVD can make long runs slow",
    )
    parser.add_argument("--mu", type=float, help="initial IALM penalty in normalized units")
    parser.add_argument("--rho", type=float, default=1.6)
    parser.add_argument(
        "--solver",
        choices=("classical", "weighted_fixed", "weighted_reweighted"),
        default="classical",
    )
    parser.add_argument(
        "--weighted-weights",
        type=float,
        nargs="+",
        help="fixed nondecreasing weights (length min(spectrogram.shape))",
    )
    parser.add_argument(
        "--weight-constant",
        type=float,
        help="inverse-weight C in normalized-magnitude units",
    )
    parser.add_argument(
        "--weight-epsilon",
        type=float,
        help="inverse-weight epsilon in normalized-magnitude units",
    )
    parser.add_argument("--svd-backend", choices=("full", "partial", "randomized"), default="full")
    parser.add_argument("--target-rank", type=int, help="required with partial or randomized SVD")
    parser.add_argument("--oversampling", type=int, default=8, help="extra Gaussian sketch columns")
    parser.add_argument("--power-iterations", type=int, default=1)
    parser.add_argument(
        "--random-state", type=int, default=0, help="PCG64 seed for randomized IALM"
    )
    parser.add_argument("--mask-kind", choices=("soft", "binary"), default="soft")
    parser.add_argument("--mask-power", type=float, default=1.0)
    parser.add_argument("--mask-epsilon", type=float, default=1e-12)
    parser.add_argument(
        "--input-normalization",
        choices=("frobenius", "rms"),
        default="frobenius",
        help="scalar solver-input normalization; rms matches the speed pilot",
    )
    parser.add_argument(
        "--row-scaling",
        choices=("none", "partial", "clipped_full"),
        default="none",
        help="experimental frequency-row scaling; changes the RPCA objective",
    )
    return parser


def main() -> int:
    parser = _parser()
    args = parser.parse_args()

    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    if not math.isfinite(args.start_seconds) or args.start_seconds < 0:
        parser.error("--start-seconds must be finite and nonnegative")
    if args.duration_seconds is not None and (
        not math.isfinite(args.duration_seconds) or args.duration_seconds <= 0
    ):
        parser.error("--duration-seconds must be finite and positive")

    try:
        info = sf.info(args.input)
    except (OSError, RuntimeError) as error:
        parser.error(f"cannot read audio metadata: {error}")
    if args.start_seconds >= info.frames / info.samplerate:
        parser.error("--start-seconds is past the end of the input file")
    start_frame = round(args.start_seconds * info.samplerate)
    if start_frame >= info.frames:
        parser.error("--start-seconds is past the end of the input file")
    frames = (
        -1
        if args.duration_seconds is None
        else max(1, round(min(args.duration_seconds, info.duration) * info.samplerate))
    )

    try:
        audio, sample_rate = sf.read(
            args.input,
            start=start_frame,
            frames=frames,
            dtype="float64",
            always_2d=False,
        )
    except (OSError, RuntimeError) as error:
        parser.error(f"cannot read audio: {error}")
    if audio.size == 0:
        parser.error("selected audio excerpt is empty")

    try:
        config = PipelineConfig(
            stft=STFTConfig(
                sample_rate=sample_rate,
                n_fft=args.n_fft,
                hop_length=args.hop_length,
            ),
            lambda_scale=args.lambda_scale,
            tolerance=args.tolerance,
            dual_tolerance=args.dual_tolerance,
            max_iterations=args.max_iterations,
            mu=args.mu,
            rho=args.rho,
            svd_backend=args.svd_backend,
            target_rank=args.target_rank,
            oversampling=args.oversampling,
            power_iterations=args.power_iterations,
            random_state=args.random_state,
            solver=args.solver,
            weighted_weights=(
                tuple(args.weighted_weights) if args.weighted_weights is not None else None
            ),
            weight_constant=args.weight_constant,
            weight_epsilon=args.weight_epsilon,
            mask_kind=args.mask_kind,
            mask_power=args.mask_power,
            mask_epsilon=args.mask_epsilon,
            row_scaling=args.row_scaling,
            input_normalization=args.input_normalization,
        )
    except (TypeError, ValueError) as error:
        parser.error(str(error))

    duration = audio.shape[0] / sample_rate
    output_dir = args.output_dir or Path("artifacts/separated") / args.input.stem
    outputs = [output_dir / name for name in ("vocals.wav", "accompaniment.wav", "run.json")]
    existing = [args.input]
    for path in outputs:
        if path.exists() and not path.is_file():
            parser.error(f"output path is not a regular file: {path}")
        if any(
            path.resolve() == other.resolve()
            or (path.exists() and other.exists() and path.samefile(other))
            for other in existing
        ):
            parser.error(f"output path aliases the input or another output: {path}")
        existing.append(path)
    print(
        f"Separating {duration:.2f}s at {sample_rate} Hz with {args.solver} "
        f"({args.svd_backend} SVD) "
        f"(max {args.max_iterations} iterations).",
        flush=True,
    )
    started = time.perf_counter()
    try:
        result = separate(audio, config=config)
    except (TypeError, ValueError) as error:
        parser.error(str(error))
    except KeyboardInterrupt:
        print("Interrupted; no output files were written.", file=sys.stderr)
        return 130
    elapsed = time.perf_counter() - started

    float_limit = np.finfo(np.float32).max
    for estimate in (result.vocals, result.accompaniment):
        if not np.all(np.isfinite(estimate) & (np.abs(estimate) <= float(float_limit))):
            parser.error("estimate exceeds finite FLOAT WAV range")

    output_dir.mkdir(parents=True, exist_ok=True)
    sf.write(output_dir / "vocals.wav", result.vocals, sample_rate, subtype="FLOAT")
    sf.write(
        output_dir / "accompaniment.wav",
        result.accompaniment,
        sample_rate,
        subtype="FLOAT",
    )
    run_info = {
        "start_frame": start_frame,
        "input_path": str(args.input),
        "input_name": args.input.name,
        "sample_rate": sample_rate,
        "input_channels": info.channels,
        "processed_samples": int(audio.shape[0]),
        "duration_seconds": duration,
        "start_seconds": args.start_seconds,
        "elapsed_seconds": elapsed,
        "config": {
            "n_fft": args.n_fft,
            "window": config.stft.window,
            "win_length": config.stft.effective_win_length,
            "hop_length": args.hop_length,
            "lambda_scale": args.lambda_scale,
            "tolerance": args.tolerance,
            "dual_tolerance": args.dual_tolerance,
            "max_iterations": args.max_iterations,
            "mu": args.mu,
            "rho": args.rho,
            "solver": args.solver,
            "weighted_weights": args.weighted_weights,
            "weight_constant": args.weight_constant,
            "weight_epsilon": args.weight_epsilon,
            "svd_backend": args.svd_backend,
            "target_rank": args.target_rank,
            **(
                {
                    "oversampling": args.oversampling,
                    "power_iterations": args.power_iterations,
                    "random_state": args.random_state,
                }
                if args.svd_backend == "randomized"
                else {}
            ),
            "mask_kind": args.mask_kind,
            "mask_power": args.mask_power,
            "mask_epsilon": args.mask_epsilon,
            "row_scaling": args.row_scaling,
            "input_normalization": args.input_normalization,
        },
        "diagnostics": _json_compatible(result.diagnostics),
    }
    (output_dir / "run.json").write_text(
        json.dumps(run_info, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(f"Finished in {elapsed:.1f}s: {result.stop_reason}; converged={result.converged}")
    print(f"Wrote vocals.wav, accompaniment.wav, and run.json to {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
