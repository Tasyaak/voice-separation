# BENCH-01 | Reduced-scope pipeline benchmark on held-out MUSDB18 test clips

**Status:** reduced-scope benchmark; the main numerical backend comparison is
not complete.

**Protocol:** [experiments/EXP-2026-12-16-bench-01/protocol.md](../experiments/EXP-2026-12-16-bench-01/protocol.md)
**Artifacts:** [manifest](../experiments/EXP-2026-12-16-bench-01/manifest.json),
[per-track results](../experiments/EXP-2026-12-16-bench-01/per_track.json),
[summary](../experiments/EXP-2026-12-16-bench-01/summary.json),
[integrity hashes](../experiments/EXP-2026-12-16-bench-01/integrity.json).

This reduced-scope benchmark runs the current `main` STFT + RPCA pipeline on **held-out
MUSDB18 test clips** using the six-clip subset fixed before measurement in the
protocol. It compares the default pipeline with the opt-in row-scaling and
input-normalization variants ported from the earlier preconditioning work.
It does not compare full, partial, or randomized SVD backends, or weighted RPCA.

## Setup

- **Data:** six `test/*.stem.mp4` clips selected by SHA-256 ordering with seed
  `20261215`, excluding the recording title shared with DSD100 Dev validation;
  6 seconds each at offset 0; mono 22.05 kHz after full stem decode and
  `resample_poly(..., 1, 2)`.
- **Pipeline:** classical full-SVD IALM, `lambda_scale=1.0`,
  `tolerance=1e-7`, `dual_tolerance=1e-5`, `rho=1.6`, soft mask power 1,
  `max_iterations=4000`, Hann STFT `n_fft=512`, `hop_length=256`.
- **Arms:** only input preprocessing varies:
  - `base`: `row_scaling=none`, `input_normalization=frobenius`
  - `plain_clipped`: `clipped_full`, `frobenius`
  - `rms_base`: `none`, `rms`
  - `rms_clipped`: `clipped_full`, `rms`
- **Measurement:** one pinned CPU core, all BLAS/OMP/MKL/NUMEXPR thread counts
  = 1, one fresh child process per clip/arm, one timed run per cell. Wall time
  covers `separate()` from decoded mono waveform to returned arrays. SVD time
  wraps the solver SVT calls during that solve. Peak RSS is the child process
  `ru_maxrss`; all arms share the interpreter/audio baseline.
- **Metrics:** `voice_separation.metrics.evaluate_track(..., bss=True)`:
  whole-signal `mir_eval` BSS Eval v3 SDR/SIR/SAR, NSDR relative to the
  unprocessed mixture, and SI-SDR plus SI-SDR improvement. No permutation.

## Runtime, convergence, and memory

Medians over six held-out clips; arrows indicate better direction.

| Arm | Time (s) ↓ | SVT-call time (s) ↓ | SVT-call share ↓ | Sweeps ↓ | Peak RSS (MiB) ↓ | Converged / caps |
|---|---:|---:|---:|---:|---:|---:|
| `base` | 69.74 | 66.46 | 95.3% | 4000.0 | 118.2 | 1/6 / 5 |
| `plain_clipped` | 40.05 | 38.17 | 95.2% | 2297.5 | 117.4 | 6/6 / 0 |
| `rms_base` | 8.46 | 8.00 | 94.6% | 496.0 | 115.8 | 6/6 / 0 |
| `rms_clipped` | 6.22 | 5.88 | 94.4% | 360.5 | 115.0 | 6/6 / 0 |

**Interpretation.**

- Almost all measured wall time is inside low-rank SVT calls (94–95%). The
  recorded `svd_seconds` is **SVT-call wall time**, not pure SVD factorization
  time: it also includes the backend's validation, thresholding, diagnostic,
  and output-assembly work.
- `base` reached the 4000-sweep cap on 5 of 6 held-out clips, so its timing is
  a fixed-budget baseline, not a converged-baseline measurement.
- `rms_base` and `rms_clipped` converged on every clip. Relative to the capped
  `base` timing, median wall-time ratios are about 8.25× and 11.2×. These are
  descriptive ratios under different effective stopping scales, **not** an
  objective-preserving, equal-accuracy RPCA acceleration. The `base` arm hit
  its iteration cap on five clips, while both RMS arms converged.
- Most of the apparent speedup is from `input_normalization="rms"`, not row
  clipping: `rms_base` is 8.46 s median, and adding clipped row scaling lowers
  it to 6.22 s (about 1.36× further). `plain_clipped` alone reduces 69.74 s to
  40.05 s while also changing the solver objective.
- Peak RSS differs by only about 3 MiB across arms; this benchmark does not
  show a meaningful memory advantage. `base` and `rms_clipped` share the same
  audio/interpreter baseline.

## Separation metrics

Medians over six held-out clips; all values in dB; higher is better.

| Arm | V SDR | V SIR | V SAR | V NSDR | V SI-SDR | V SI-SDR improvement | A SDR | A SIR | A SAR | A NSDR | A SI-SDR | A SI-SDR improvement |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `base` | −7.842 | −7.032 | 7.044 | −0.335 | −8.214 | **−0.451** | 5.655 | 8.817 | 9.305 | −2.728 | 5.075 | **−3.005** |
| `plain_clipped` | −7.798 | −6.954 | 6.538 | −0.360 | −8.190 | **−0.498** | 5.826 | 8.760 | 9.715 | −2.520 | 5.272 | **−2.924** |
| `rms_base` | −7.842 | −7.032 | 7.043 | −0.335 | −8.214 | **−0.451** | 5.655 | 8.817 | 9.306 | −2.728 | 5.075 | **−3.005** |
| `rms_clipped` | −7.798 | −6.955 | 6.538 | −0.361 | −8.190 | **−0.498** | 5.826 | 8.760 | 9.715 | −2.521 | 5.272 | **−2.925** |

Paired per-track Vocal/Accompaniment SDR deltas versus `base`:

| Arm | V ΔSDR | V SDR wins | A ΔSDR | A SDR wins |
|---|---:|---:|---:|---:|
| `plain_clipped` | −0.094 | 2/6 | +0.052 | 5/6 |
| `rms_base` | 0.000 | 3/6 | 0.000 | 4/6 |
| `rms_clipped` | −0.095 | 2/6 | +0.052 | 5/6 |

**Interpretation.**

- `rms_base` reproduces `base` dataset medians to displayed precision (paired
  median delta 0.000 dB) while converging in far fewer sweeps.
- Clipped row scaling gives a tiny median vocal SDR decrease and a tiny
  accompaniment SDR increase under both normalizations; four- and two-track
  disagreement means this is not a quality-improvement claim.
- The absolute held-out vocal SDR values are negative under this short-clip,
  untuned full-SVD pipeline; this benchmark compares arms under the frozen
  protocol and does not claim good absolute singing-voice separation. It uses
  `mir_eval` whole-signal BSS Eval v3 and must not be pooled with the earlier
  `museval` v4 frame-median development numbers from the PR #15 branch.
- Median SI-SDR improvement is negative for both sources in all four arms:
  approximately −0.45 to −0.50 dB for vocals and −2.92 to −3.01 dB for
  accompaniment. These clips therefore show no positive SI-SDR improvement
  over using the mixture as the estimate.
- `base` and `rms_base` medians being nearly identical is consistent with the
  earlier development finding: RMS normalization mainly changes the scalar
  solver gain and effective relative stopping scale, not the model objective.
  Clipped row scaling changes the weighted PCP objective.

## Validation context from the earlier branch

The earlier PR #15-based preconditioning branch (commit `c89a7b1`, branch
`feat/preconditioning-pipeline`) measured the same four arms on six
development clips with `museval` v4 image-mode metrics: `base` capped at 4000
sweeps on all six, `plain_clipped` improved runtime with small paired changes,
and `rms_clipped` was fastest with very small SDR changes. Those numbers are
development validation evidence only, use a different metric implementation,
and are **not** pooled with the held-out `mir_eval` results here. The present
`main` pipeline is the implementation of record for BENCH-01.

## Limitations and deferred work

- Six held-out clips of six seconds, mono 22.05 kHz, one CPU core, one timed
  run per arm/clip; no repeated timing dispersion, stereo/44.1 kHz full-track
  evaluation, or listening test.
- Partial/randomized SVD and weighted-RPCA arms are not included: target rank,
  randomized sketch settings, and inverse-reweighting parameters were not
  selected and frozen using validation data. A real-audio comparison of those
  methods remains untested. In particular, no weighted-solver initialization,
  reweighting, or lookahead-SVD timing is reported here.
- No statistical confidence interval is reported for six clips; per-track rows
  and paired win counts are provided instead.
- Audio arrays are not committed; raw per-track/summary JSON and hashes are
  committed under `experiments/EXP-2026-12-16-bench-01/`.

## Scaling interpretation and stopping-tolerance control

The three effects in this experiment must be kept separate:

- **Scalar input normalization** multiplies the entire spectrogram by one
  scalar and preserves the PCP model after restoring component units. With the
  solver's default initialization, however, the logged dual residual changes
  inversely with that scalar.
- **Frequency-row scaling** multiplies rows by different positive weights.
  It changes the PCP objective and is not a scalar normalization.
- **SVD backend selection** changes how the low-rank proximal step is
  computed; it is an algorithmic approximation/acceleration question, not a
  preprocessing arm in this experiment.

For an unscaled magnitude matrix with shape $m\times n$, let
$g=\sqrt{mn}$. RMS normalization uses
$\|M\|_F/g$ as its scale, so its normalized solver input is $g$ times the
Frobenius-normalized input. Since the dual residual scales inversely with
input gain, equivalent stopping requires

$$
\texttt{dual\_tolerance}_{\rm RMS}
=\frac{\texttt{dual\_tolerance}_{\rm Frobenius}}{g}
=\frac{\texttt{dual\_tolerance}_{\rm Frobenius}}{\sqrt{mn}}.
$$

The held-out RMS arms retained the same numerical `dual_tolerance` as the
Frobenius arm, so they did **not** use equivalent stopping thresholds. No
validation-only equal-tolerance control was run in this corrective pass; the
formula is derived from the solver's residual definition and gain scaling.
The measured 8.25×/11.2× ratios must therefore not be described as equal-
accuracy acceleration.

## BENCH-01 completion assessment

This is a reproducible **reduced-scope preconditioning benchmark**, not the
full BENCH-01 numerical comparison. It provides held-out audio measurements
for four preprocessing arms, but it does not test partial/randomized SVD or
weighted RPCA on audio and does not include a validation-selected method
configuration. The task should remain in Review or be marked Done only with
the reduced scope stated explicitly; the full backend/weighted comparison is
still open.

## Reproduce

```bash
export PYTHONPATH="$PWD/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
taskset -c 0 .venv/bin/python scripts/run_bench_01.py \
  --output artifacts/EXP-2026-12-16-bench-01-replay
```
