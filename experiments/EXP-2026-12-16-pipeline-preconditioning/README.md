# PR #15 pipeline with optional preconditioned speed variant

Base: PR #15 (`feat/PIPE-01-end-to-end-pipeline`), commit `996fb66`.
This branch adds opt-in settings to the actual PR #15 pipeline/CLI:

- `PipelineConfig.row_scaling`: `none` (default), `partial`, `clipped_full`
- `PipelineConfig.input_normalization`: `frobenius` (default), `rms`
- matching `scripts/separate_audio.py` flags and `run.json` fields
- mathematical/usage notes: `docs/preconditioning-pipeline.md`
- tests for default behavior, weights/restoration, and RMS scaling

The default configuration is unchanged. `clipped_full` is a changed RPCA
objective (`||DL||_* + lambda sum(w_i |S_ij|)`), not objective-preserving
preconditioning. `rms` is a scalar solver-input convention.

## Benchmark rerun

Same six development clips as the preceding speed comparison: both DSD100 Dev
clips (5 s offset) and four hash-selected MUSDB18 train clips (0 s offset), 6 s
each. Profile matches the earlier speed pilot: mono at 22.05 kHz, Hann STFT
512/256, full SVD IALM, max 4000 iterations, lambda scale 1.0. One warmed
single-core CPU run per variant/clip with BLAS/OMP threads pinned to 1. No test
split is used. Arrows: ↑ higher is better; ↓ lower is better. All values in dB.
Raw results: `benchmark.json`; manifest: `benchmark-manifest.json`.

### Runtime, convergence, and quality

| Dataset | Variant | Median time (s) ↓ | Median sweeps ↓ | Cap hits ↓ | V SDR ↑ | A SDR ↑ |
|---|---|---:|---:|---:|---:|---:|
| DSD100 (2) | base (`none`, Frobenius) | 68.52 | 4000 | 2 | 3.259 | 4.487 |
| | `plain_clipped` | 54.33 | 3215 | 1 | 3.263 | 4.461 |
| | `rms_base` | 9.57 | 581.5 | 0 | 3.259 | 4.487 |
| | `rms_clipped` (fastest) | **7.81** | **471.5** | **0** | 3.263 | 4.461 |
| MUSDB18 (4) | base (`none`, Frobenius) | 68.34 | 4000 | 4 | 1.160 | 4.567 |
| | `plain_clipped` | 42.83 | 2518.5 | 1 | 1.320 | 4.451 |
| | `rms_base` | 8.55 | 507.5 | 0 | 1.160 | 4.567 |
| | `rms_clipped` (fastest) | **6.50** | **380.5** | **0** | 1.320 | 4.451 |

All pinned metrics in `benchmark.json`:

- `rms_base` matches `base` on every dataset-level metric to ≤0.001 dB (most
  differences ≤0.0003 dB), despite ~7–8× lower runtime. It is the largest speed
  contributor.
- `clipped_full` under Frobenius gives **1.26×** (DSD) and **1.60×** (MUSDB)
  median speedup; on one DSD and one MUSDB clip it still hits the cap, so it is
  not uniformly faster. On DSD track 081 it is slightly slower
  (67.79 vs 67.80 s) and gives −0.064 dB vocal SDR.
- `rms_clipped` is fastest and converged on all six clips: **8.8×** faster than
  the fixed-budget base on DSD and **10.5×** on MUSDB. Its paired SDR deltas vs
  base are +0.003/+0.053 dB for vocals and −0.026/−0.014 dB for accompaniment
  (DSD/MUSDB medians). Those are small, track-dependent changes, not a quality
  improvement claim.
- **Attribution caveat:** most of the speed gain is `input_normalization=rms`,
  not row clipping. `rms_base` is 7–8× faster with essentially identical
  outputs/metrics; clipping adds ~1.2–1.3× on top (9.57→7.81 s DSD,
  8.55→6.50 s MUSDB). RMS normalization changes the effective dual stopping
  tolerance by the input gain convention; results match here, but it is not a
  stricter-equivalence proof. If strict baseline stopping convention matters,
  use `plain_clipped` only.

### Full metrics table

| Dataset | Variant | V SDR | V SIR | V SAR | V NSDR | V SI-SDR | A SDR | A SIR | A SAR | A NSDR | A SI-SDR |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DSD100 | base | 3.259 | 2.379 | 7.769 | 4.706 | 0.648 | 4.487 | 3.876 | 10.507 | 3.041 | 1.617 |
| DSD100 | plain_clipped | 3.263 | 2.494 | 7.540 | 4.709 | 0.651 | 4.461 | 3.814 | 10.841 | 3.015 | 1.639 |
| DSD100 | rms_base | 3.259 | 2.380 | 7.769 | 4.706 | 0.649 | 4.487 | 3.876 | 10.507 | 3.041 | 1.617 |
| DSD100 | rms_clipped | 3.263 | 2.494 | 7.540 | 4.709 | 0.651 | 4.461 | 3.814 | 10.841 | 3.015 | 1.639 |
| MUSDB18 | base | 1.160 | −1.087 | 7.562 | 4.778 | −1.374 | 4.567 | 5.593 | 9.734 | 0.956 | 2.913 |
| MUSDB18 | plain_clipped | 1.320 | −0.958 | 7.452 | 4.897 | −1.438 | 4.451 | 5.522 | 10.099 | 0.896 | 2.866 |
| MUSDB18 | rms_base | 1.160 | −1.087 | 7.563 | 4.778 | −1.375 | 4.567 | 5.593 | 9.734 | 0.956 | 2.913 |
| MUSDB18 | rms_clipped | 1.320 | −0.958 | 7.452 | 4.897 | −1.438 | 4.451 | 5.522 | 10.099 | 0.896 | 2.866 |

## Demo artifact

`demo.json` and `spectrograms.png` are from DSD100 Dev track 055
(“Angels In Amplifiers – I'm Alright”), seconds 5–15, mono 22.05 kHz, STFT
512/256, max 4000 iterations, base vs `rms_clipped`:

| Variant | Seconds ↓ | Sweeps ↓ | Converged | V SDR ↑ | V SIR ↑ | V SAR ↑ | V NSDR ↑ | V SI-SDR ↑ | A SDR ↑ |
|---|---:|---:|:---:|---:|---:|---:|---:|---:|---:|
| base | 95.79 | 4000 | no (cap) | 3.428 | 2.358 | 8.731 | 5.953 | 1.142 | 5.153 |
| rms_clipped | 9.00 | 372 | yes | 3.512 | 2.482 | 8.523 | 6.037 | 1.147 | 5.181 |

The demo's base run hit the cap; its quality is close to, not proof of equality
to, a converged base. Accumulated audio outputs are under the root ignored
directory `artifacts/EXP-2026-12-16-pipeline-demo/audio/`:
`base_{vocals,accompaniment}.wav`, `rms_clipped_{vocals,accompaniment}.wav`,
`mixture.wav`, and reference stems. CLI verification on the same mixture:
`artifacts/EXP-2026-12-16-pipeline-demo/cli-rms-clipped/` with `run.json`,
9.04 s, 372 sweeps, converged. The CLI demo uses `--row-scaling clipped_full
--input-normalization rms --n-fft 512 --hop-length 256 --max-iterations 4000`.

## Reproduce

From a clean checkout of this branch with pinned archives and extracted DSD
data (`make data-extract` for the extracted reference WAVs):

```bash
export PYTHONPATH="$PWD/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
taskset -c 0 python scripts/run_preconditioning_experiments.py \
  --output artifacts/EXP-2026-12-16-pipeline-benchmark \
  --profile pilot --variants base plain_clipped rms_base rms_clipped \
  --max-iterations 4000 --only-benchmark
taskset -c 0 python scripts/run_preconditioning_experiments.py \
  --output artifacts/EXP-2026-12-16-pipeline-demo \
  --profile pilot --variants base rms_clipped \
  --demo-max-iterations 4000 --demo-duration 10 --only-demo
```

The benchmark is a one-run-per-cell single-core comparison on short development
clips, not a statistical or held-out quality claim. Audio arrays are not
committed; `spectrograms.png` is committed for slide use. Nothing was pushed.
