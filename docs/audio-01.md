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
- Frame times follow SciPy's slice convention: column `j` is centred on
  sample `(j + p_min) * hop_length` with `p_min = cfg.transform().p_min`.
  For the default 2048/512 Hann transform `p_min = -1`, so the first columns
  are centred on samples −512, 0, 512, 1024 and **column 1** is centred on
  time zero. Use `spec.frame_centers` (samples) or `spec.times` (seconds,
  `ShortTimeFFT.t`) instead of `j * hop_length`; assuming the latter shifts
  frame-level masks (F0, VAD) by one hop, 11.6 ms at 44.1 kHz. An impulse
  test pins this: an impulse at sample 0 gives DC magnitudes
  `[0.5, 1.0, 0.5, 0.0]` in the first four columns.
- The signal is zero-padded at both ends; `istft` is trimmed to the stored
  length. `ShortTimeFFT` needs SciPy 1.12 or newer (declared in
  `pyproject.toml`).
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
- `eps` sits in the soft-mask denominator. Empty bins (`L = S = 0`) go to
  the accompaniment, and quiet bins are pushed toward it too: with
  `|L| = |S| = 1e-6`, `p = 2` and the default `eps = 1e-12`, `W_v = 1/3`.
  The effect depends on the input scale.
- The soft ratio is computed after dividing both parts by `max(|S|, |L|)`
  per bin, so `|S|^p` cannot overflow (`L = S = 1e154`, `p = 2` gives 0.5);
  it equals the unscaled formula up to rounding (tested to `1e-13`).
- Both masks multiply the **original complex mixture STFT**, so both estimates
  reuse the mixture phase and `W_v X + W_a X = X`. Consequently
  `vocals + accompaniment` reproduces the mixture up to round-trip error.
  This validates complementarity, not separation quality.
- `ideal_ratio_masks(|V|, |A|, power=2)` is an **idealized reference
  estimator**: it uses the true stems, so it is never a method, but it is not
  an upper bound on mask-based separation with the mixture phase. Another
  complementary oracle (a clipped phase-aware ratio) scored higher on both
  validation tracks in the independent review, and power 1 beats power 2 on
  a two-impulse example. Likewise the unprocessed mixture is a reference
  baseline, not a lower bound: an estimator can score below it.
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
- Degenerate cases are explicit, never replaced by a finite penalty:
  `nan` = undefined (silent or constant reference, or a silent estimate,
  whose target and distortion are both zero); `+inf` = nonzero exact multiple
  of the reference; `−inf` = nonzero estimate orthogonal to the reference.
  "Zero energy after centring" is judged relative to the uncentred signal,
  so the rule is scale-invariant. Differences use `score_difference`:
  `nan` if either side is `nan` or for `inf − inf`.
- `bss=True` adds whole-signal BSS Eval `sdr`, `sir`, `sar` from
  `mir_eval.separation.bss_eval_sources` (no permutation search) and
  `nsdr = SDR(estimate) - SDR(mixture)`.
- Both vocals and accompaniment are always scored.
- `summarize` gives mean, median, a percentile-bootstrap interval for the
  median (seeded), and an optional weighted mean. It raises on `nan` unless
  `undefined="omit"`, which excludes them and reports the count in
  `Summary.undefined`; infinite scores are kept and counted in
  `Summary.infinite`. The length-weighted mean of
  NSDR is GNSDR. `[verify]` that the source paper reports GNSDR with length
  weights and whole-signal (not framewise) BSS Eval.
- SI-SDR and BSS Eval SDR are different metrics; never put them in one column.

Checks in `tests/test_metrics.py`: SI-SDR equals 20 dB on a constructed case,
scale/offset/sign invariance, `+inf` for a perfect estimate, zero improvement
for the identity estimate, deterministic bootstrap, rejection of bad input,
and the degenerate-case policy through `evaluate_track` and `summarize`
(silence, zero and constant references at scales 1e−150 to 1e150,
orthogonality, exact recovery, `inf − inf`).
The BSS Eval test is skipped when `mir_eval` is not installed; run it with
`make test` (all locked extras) before merging.

## Open items

- `[verify]` mask power and GNSDR convention against the paper PDF.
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
| mixture (reference baseline) | −2.31 / −3.65 | 2.27 / 3.61 |
| RPCA, soft mask, p = 1 | 1.27 / −3.61 | 4.98 / 1.81 |
| RPCA, binary mask | 1.07 / −3.81 | 2.56 / −1.27 |
| oracle ratio mask, p = 2 (idealized reference) | 12.81 / 10.58 | 15.17 / 14.40 |

Observations, not conclusions (two tracks, no tuning):

- The pipeline runs and is consistent: both IALM runs converged (241 and 266
  sweeps, about 8 minutes each with full SVD on a 1025 × ~3800 matrix), and
  every mask has complement error 0.
- RPCA with the soft mask improves vocals by 3.58 dB on 055 and by 0.04 dB on
  081; on 081 the accompaniment gets worse (−1.80 dB). The soft mask beats the
  binary one on both tracks and both sources.
- At the default `lambda = 1/sqrt(max(m, n))` and no scaling, the low-rank part
  has rank 621 and 599 and the sparse part is 75% and 73% nonzero. This is far
  from "low rank + sparse". Common input scaling belongs to PIPE-01 and
  validation tuning of `lambda_scale` to TUNE-01; this unscaled run is only
  an interface check.
- 37% of time-frequency entries have a negative `L` or `S` (`clipped_entries`
  in the manifest). Unconstrained PCP does not respect nonnegative
  magnitudes; masks use `|L|` and `|S|`, and this should be reported.
- The power-2 oracle scores about 10 dB above RPCA. This shows room for
  improvement but is not a bound: other oracle masks with the same mixture
  phase score higher. The binary mask on 081 also scores below the mixture
  baseline for the accompaniment.
- Provenance: the run was made from an uncommitted working tree with system
  NumPy 2.5.3 and SciPy as recorded, not from the uv lock; the commit and
  CPU model were not recorded and are marked unknown in the run manifest.
  The metric changes made after review only affect degenerate inputs; the
  recorded rows contain none, and the mixture and oracle rows were recomputed
  after the changes and match (see the run manifest).
