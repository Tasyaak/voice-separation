# BENCH-01 protocol — controlled pipeline benchmark on held-out MUSDB18 test clips

Written before running the held-out benchmark on 2026-12-16. The defaults of
the main pipeline are unchanged; row scaling and input normalization are opt-in.

## Question

Under the current `main` STFT + RPCA pipeline, how do the four frozen
preconditioning/configuration arms compare on held-out audio in separation
quality, wall time, SVD time, iteration count, peak memory, numerical
residuals, and convergence status?

## Frozen validation settings

The following settings were already used/frozen in the development pilot on
the six validation/dev clips (two DSD100 Dev + four MUSDB18 train excerpts):
22,050 Hz mono, Hann STFT `n_fft=512`, `hop_length=256`, classical full-SVD
IALM, `lambda_scale=1.0`, `tolerance=1e-7`, `dual_tolerance=1e-5`, `rho=1.6`,
soft mask power `1.0`, `max_iterations=4000`, and the four arm definitions
below. No hyperparameter is selected using held-out MUSDB18 test audio.

## Held-out data

- Archive: `data/raw/MUSDB18-7-STEMS.zip`, checksum-pinned in the benchmark
  manifest (`365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3`).
- Split: `test/`, never decoded in earlier validation runs.
- Selection: the first **6** `test/*.stem.mp4` members sorted by
  `SHA-256("20261215:" + member)`; exclude the recording title
  `Angels In Amplifiers - I'm Alright`, which is DSD100 Dev track 055 and
  therefore was used during validation.
- Excerpt: first 6.0 s (`offset=0`). Decode all four stems fully with ffmpeg,
  slice by sample, average channels to mono, downsample 44.1 kHz to 22.05 kHz;
  vocals reference is the vocals stem; accompaniment reference is
  `drums + bass + other`; mixture is `vocals + accompaniment`.
- DSD100 Test is not used in this benchmark.

## Arms

All arms use the same pipeline, SVD backend (full), mask (soft p=1), solver,
tolerances, iteration cap, and hardware. Only the explicitly named input
preprocessing differs:

| Arm | `row_scaling` | `input_normalization` |
|---|---|---|
| `base` | `none` | `frobenius` |
| `plain_clipped` | `clipped_full` | `frobenius` |
| `rms_base` | `none` | `rms` |
| `rms_clipped` | `clipped_full` | `rms` |

`plain_clipped` and `rms_clipped` change the weighted PCP objective; `rms`
changes the scalar solver normalization and therefore the relative dual
stopping scale. These are not objective-preserving preconditioners.

## Measurement protocol

- One pinned CPU core (`taskset -c 0`), with `OPENBLAS_NUM_THREADS=1`,
  `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`.
- One timed run per clip/arm (no repeated timing dispersion), in a fresh child
  process per clip/arm so peak RSS is not contaminated by earlier arms.
- **Wall time**: `time.perf_counter()` around `separate()` from decoded mono
  waveform to returned vocal/accompaniment arrays; excludes archive decoding,
  metrics, and file I/O.
- **SVD time**: cumulative time spent inside the low-rank SVT call(s) during
  that solve, measured by wrapping the solver's SVT entry point; reported with
  call count and fraction of wall time.
- **Memory**: child peak RSS from `resource.getrusage`, plus sampled/pre-solve
  baseline RSS; absolute peak includes common interpreter/audio baseline.
- **Numerical diagnostics**: final primal/dual residual, iterations, effective
  rank, stop reason, converged flag, original-coordinate relative primal
  residual, complementarity/reconstruction error, row-weight extrema.
- **Separation metrics**: project `metrics.evaluate_track` with `bss=True` on
  both sources: whole-signal BSS Eval v3 via `mir_eval` SDR/SIR/SAR, NSDR
  relative to the unprocessed mixture, and SI-SDR plus SI-SDR improvement.
  No permutation search. These are **not** mixed with the earlier museval v4
  frame-median development numbers.

## Reporting and limitations

Report per-track rows, per-arm medians, cap/convergence counts, and paired
per-track deltas versus `base`. The held-out subset has only six clips, each
six seconds, mono 22.05 kHz; this is a bounded course-project benchmark, not a
full-track, stereo, 44.1 kHz, or leaderboard result. Partial/randomized SVD
and weighted-RPCA arms are not included because their target-rank / weight
settings have not been frozen by a validation study; this is recorded as an
explicit open limitation rather than silently tuning on test audio.
