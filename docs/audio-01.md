# AUDIO-01, MASK-01, EVAL-01 · Audio front end, masks, metrics

Owner: L. Reviewers: O for numerical interfaces, A for mask math, K for the
reporting contract. All numbers below are test tolerances, not results.

## Output contract

| Object | Shape | Dtype | Meaning |
|---|---|---|---|
| mono signal | `(samples,)` | float64 | input of `stft`, output of `istft` |
| `Spectrogram.complex` | `(n_fft // 2 + 1, frames)` | complex128 | rows = frequency, columns = time |
| `Spectrogram.magnitude` | same | float64 | `abs(complex)`, the RPCA input `M` |
| `Masks.vocal`, `Masks.accompaniment` | same | float64 | in `[0, 1]`, sum to 1 |
| `Separation.vocals`, `.accompaniment` | `(samples,)` | float64 | original signal length |

The orientation matches `voice_separation.rpca.ialm`, so
`ialm(stft(x, cfg).magnitude)` needs no transposition.

## AUDIO-01 · STFT/ISTFT (`stft.py`)

```python
from voice_separation.stft import STFTConfig, istft, mixture, stft, to_mono

cfg = STFTConfig(sample_rate=44100, n_fft=2048, hop_length=512)  # window="hann"
x = mixture(vocals, accompaniment)          # x = v + a, same length and channels
spec = stft(to_mono(x), cfg)                 # Spectrogram(complex, length, config)
x_back = istft(spec.complex, spec.length, cfg)
```

- Both transforms come from one `scipy.signal.ShortTimeFFT` built from the
  config, so window, hop, FFT length and padding cannot drift apart.
- Frames are centred on multiples of `hop_length`, starting at sample 0; the
  signal is zero-padded at both ends. `istft` is trimmed to the stored length.
- The window is periodic (`get_window(..., fftbins=True)`). The config is
  rejected if the window/hop pair violates the nonzero overlap-add (NOLA)
  condition, which is exactly when the inverse does not exist.
- Downmix policy: `to_mono` averages channels. Apply the same policy to the
  mixture and to both references.
- `|V + A| != |V| + |A|`: the STFT is additive, the magnitude is not. A test
  shows two cancelling tones whose mixture magnitude is zero.

Checks in `tests/test_stft.py`: round trip below `1e-12` relative error for
four configurations and lengths that are not multiples of the hop; STFT
additivity of `x = v + a` below `1e-13`; frequency of a test tone lands in the
expected bin; invalid configs and inputs are rejected; determinism.

## MASK-01 · Masks and reconstruction (`masks.py`)

```python
from voice_separation.masks import masks_from_components, reconstruct, mask_diagnostics

result = ialm(spec.magnitude)
masks = masks_from_components(result.low_rank, result.sparse, kind="soft", power=1.0)
sep = reconstruct(spec, masks)               # sep.vocals, sep.accompaniment
log = mask_diagnostics(masks)                # range and complement error
```

- Soft: `W_v = |S|^p / (|S|^p + |L|^p + eps)`; binary: `W_v = 1` where
  `|S| > |L|`, ties go to the accompaniment. `W_a = 1 - W_v` always.
- RPCA components may be signed; magnitudes are used and
  `Masks.clipped_entries` counts the entries where either part was negative.
  Report it, because using `|L|` changes what the PCP objective optimized.
- Empty bins (`L = S = 0`) go to the accompaniment (`W_v = 0`).
- Both masks multiply the **original complex mixture STFT**, so both estimates
  reuse the mixture phase and `W_v X + W_a X = X`. Consequently
  `vocals + accompaniment` reproduces the mixture up to round-trip error.
  This validates complementarity, not separation quality.
- `ideal_ratio_masks(|V|, |A|, power=2)` is the oracle upper reference for
  evaluation; it needs the reference stems and is never a method.
- `p`, `eps`, and the mask kind must be recorded per run. `[verify]` the
  source paper's mask power.

Checks in `tests/test_masks.py`: exact values, power, ties, empty bins, range
`[0, 1]`, complement error 0, partition identity below `1e-12`, trivial masks,
oracle mask on disjoint tones, and an interface smoke test with `ialm`.

## EVAL-01 · Metrics (`metrics.py`)

```python
from voice_separation.metrics import evaluate_track, summarize

scores = evaluate_track(
    {"vocals": v_ref, "accompaniment": a_ref},
    {"vocals": sep.vocals, "accompaniment": sep.accompaniment},
    mixture=x_mono,
    bss=True,                                # needs the `metrics` extra (mir_eval)
)
summary = summarize(per_track_nsdr, weights=track_lengths)  # weighted_mean = GNSDR
```

- `si_sdr` is implemented in NumPy (zero-mean, optimal scaling, Le Roux et
  al. 2019). `si_sdr_improvement` subtracts the score of the unprocessed
  mixture used as the estimate.
- `bss=True` adds whole-signal BSS Eval `sdr`, `sir`, `sar` from
  `mir_eval.separation.bss_eval_sources` (no permutation search) and
  `nsdr = SDR(estimate) - SDR(mixture)`.
- Both vocals and accompaniment are always scored.
- `summarize` gives mean, median, a percentile-bootstrap interval for the
  median (seeded), and an optional weighted mean. The length-weighted mean of
  NSDR is GNSDR. `[verify]` that the source paper reports GNSDR with length
  weights and whole-signal (not framewise) BSS Eval.
- SI-SDR and BSS Eval SDR are different metrics; never put them in one column.

Checks in `tests/test_metrics.py`: SI-SDR equals 20 dB on a constructed case,
scale/offset/sign invariance, `+inf` for a perfect estimate, zero improvement
for the identity estimate, deterministic bootstrap, rejection of bad input.
The BSS Eval test is skipped when `mir_eval` is not installed; run it with
`make test` (all locked extras) before merging.

## Open items

- `[verify]` mask power and GNSDR convention against the paper PDF.
- DATA-01: split manifest with checksums for the LFS archives (needs
  `git lfs pull`), then a validation-only smoke run of mixture, oracle mask,
  and RPCA baseline through `evaluate_track`.
- GAM-01 and HARM-01 are not started.

## Smoke run on real audio (EXP-2026-12-14-eval-01-smoke)

`scripts/evaluate_smoke.py` runs the modules end to end on the two
**validation** tracks of the [DATA-01 manifest](data-01.md): mono
`x = v + a`, STFT 2048/512 Hann, one full-SVD `ialm` with defaults and no
input scaling, masks, ISTFT, SI-SDR. Test tracks were not touched.
[Per-track metrics](../experiments/EXP-2026-12-14-eval-01-smoke/metrics.csv) ·
[Run manifest](../experiments/EXP-2026-12-14-eval-01-smoke/manifest.json)

| Method | Vocals SI-SDR, 055 / 081 (dB) | Accompaniment SI-SDR, 055 / 081 (dB) |
|---|---|---|
| mixture (lower reference) | −2.31 / −3.65 | 2.27 / 3.61 |
| RPCA, soft mask, p = 1 | 1.27 / −3.61 | 4.98 / 1.81 |
| RPCA, binary mask | 1.07 / −3.81 | 2.56 / −1.27 |
| oracle ratio mask, p = 2 (upper reference) | 12.81 / 10.58 | 15.17 / 14.40 |

Observations, not conclusions (two tracks, no tuning):

- The pipeline runs and is consistent: both IALM runs converged (241 and 266
  sweeps, about 8 minutes each with full SVD on a 1025 × ~3800 matrix), and
  every mask has complement error 0.
- RPCA with the soft mask improves vocals by 3.58 dB on 055 and by 0.04 dB on
  081; on 081 the accompaniment gets worse (−1.80 dB). The soft mask beats the
  binary one on both tracks and both sources.
- At the default `lambda = 1/sqrt(max(m, n))` and no scaling, the low-rank part
  has rank 621 and 599 and the sparse part is 75% and 73% nonzero. This is far
  from "low rank + sparse"; `lambda_scale` and input scaling (PIPE-01) are the
  first knobs to tune on validation.
- 37% of time-frequency entries have a negative `L` or `S` (`clipped_entries`
  in the manifest). Unconstrained PCP does not respect nonnegative
  magnitudes; masks use `|L|` and `|S|`, and this should be reported.
- The gap to the oracle mask (about 10 dB) bounds what any better
  decomposition can gain with the same mixture-phase reconstruction.
