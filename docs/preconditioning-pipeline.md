# Optional frequency-row scaling in the separation pipeline

The default pipeline is unchanged: `PipelineConfig().row_scaling == "none"` and
`input_normalization == "frobenius"` reproduce the classical RPCA baseline from
PR #15. The opt-in feature is an experimental speed/quality variant, not a
claim that classical PCP is being solved faster.

## Configuration

```python
from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig

config = PipelineConfig(
    stft=STFTConfig(sample_rate=44_100, n_fft=2048, hop_length=512),
    row_scaling="clipped_full",   # "none" (default), "partial", "clipped_full"
    input_normalization="rms",    # "frobenius" (default) or "rms"
)
result = separate(audio, config=config)
```

CLI equivalent:

```bash
python scripts/separate_audio.py input.wav --output-dir artifacts/my-run \
  --row-scaling clipped_full --input-normalization rms
```

`separate_audio.py` records `row_scaling` and `input_normalization` in
`run.json`; the Python result exposes `row_weights` and both diagnostics. The
STFT, masks, IALM tolerances, lambda, and solver backend remain the caller's
choice. Defaults preserve the original baseline.

## Row weights

For a magnitude spectrogram with frequency rows and time columns, let `rᵢ` be
the RMS of row `i` relative to the peak magnitude, and let `r_ref` be the median
positive row RMS. Then

```text
cᵢ = clip(r_ref / rᵢ, 1/4, 4)
wᵢ = cᵢ                      for clipped_full
wᵢ = sqrt(cᵢ)                for partial
```

Exact zero-energy rows have weight 1. Rows are multiplied by `wᵢ` before IALM
and the two component outputs are divided by `wᵢ` before mask construction.
`input_normalization="rms"` divides the (possibly row-scaled) magnitude by its
Root-Mean-Square entry norm before invoking IALM; `"frobenius"` divides by its
Frobenius norm (the PR #15 behavior). The latter changes only the scalar input
gain, but the stopping tolerance is relative to that gain, so iteration counts
can differ; `rms` is included to reproduce the earlier speed experiment's
solver convention. For fair quality comparisons keep this setting identical
between compared arms, or report it explicitly.

## Model interpretation

With `D = diag(wᵢ)`, running ordinary PCP on `D M / g` and undoing the scale
minimizes

```text
||D L||_* + lambda * sum_ij wᵢ |Sᵢⱼ|    subject to L + S = M.
```

This differs from classical PCP `||L||_* + lambda ||S||_1` unless all weights
are equal. It is a changed sparse/low-rank weighting, not objective-preserving
preconditioning. Inverse-scaling keeps the shape and rank/support mapping of a
fixed pair, but can change the optimizer. The earlier local pilot measured
only small SDR changes and modest speedups; see the experiment summary and
`EXP-2026-12-15-*` records. Validation and tests in this branch cover opt-in
defaults, clipping bounds, exact restoration, zero input, and scalar RMS
normalization; see `tests/test_pipeline.py`.
