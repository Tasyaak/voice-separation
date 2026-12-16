# Package layout

The classical matrix solver is available as `voice_separation.rpca.ialm`.
Its interface, numerical conventions, acceptance evidence and Windows reproduction
commands are in the [RPCA-01 baseline notes](../../docs/rpca-01.md).
Pass `svd_backend="partial", target_rank=r` for fixed-rank comparisons.
When both outer residual tests pass, a known insufficient sweep yields
`inexact_svt`; unresolved coverage alone yields `unverified_svt`. Both
return the final iterates and report `converged=False`.
Per-sweep coverage, failure handling, and validation are in the
[SVD-01 notes](../../docs/svd-01.md).
Pass `svd_backend="randomized", target_rank=r, oversampling=8, power_iterations=1,
random_state=0` for a fixed Gaussian sketch. A randomized sweep can have enough
rank while its singular vectors are inaccurate. Its record includes both
`coverage` and `prox_accuracy_verified`. See the [RSVD-01 study and CLI example](../../docs/rsvd-01.md).

The weighted low-rank penalty is available as
`voice_separation.weighted_rpca.weighted_ialm`, with the single proximal step
in `weighted_svt`. Equations, fixed-weight and inverse-singular weighting
modes, paper deviations, and nonconvexity caveats are in the
[WRPCA-01 notes](../../docs/wrpca-01.md).

The audio front end (`stft.py`), complementary masks and reconstruction
(`masks.py`), and metrics (`metrics.py`) are described, with their output
contract, in the [AUDIO-01 / MASK-01 / EVAL-01 notes](../../docs/audio-01.md).
The dataset split manifest is described in the [DATA-01 notes](../../docs/data-01.md).

Package modules (including planned work)

- `stft.py` — STFT/ISTFT and magnitude-spectrogram utilities.
- `rpca.py` - classical IALM with selectable full or fixed-rank SVT.
- `weighted_rpca.py` — weighted low-rank penalty, fixed weights, and the
  paper's inverse singular-value reweighting.
- `svd.py` - full-SVD thresholding reference, partial SVT and fixed-rank randomized SVD/SVT.
- `masks.py` — soft/complementary time-frequency masks.
- `metrics.py` — separation metrics and evaluation helpers.
- `pipeline.py` — end-to-end mixture → vocals/accompaniment workflow, including
  consistent RPCA input scaling, inverse scaling, zero-input handling, full or
  fixed-rank partial or randomized SVD selection, and convergence diagnostics.

The numerical integration entry point is `voice_separation.pipeline.separate`:

```python
from voice_separation.pipeline import PipelineConfig, separate
from voice_separation.stft import STFTConfig

config = PipelineConfig(stft=STFTConfig(sample_rate=44_100), svd_backend="full")
result = separate(mono_audio, config=config)
vocals = result.vocals
accompaniment = result.accompaniment
print(result.stop_reason, result.diagnostics)
```

The pipeline assumes audio is already sampled at `config.stft.sample_rate`;
file I/O and resampling stay with the caller. It normalizes nonzero magnitude
spectrograms by their Frobenius norm before IALM and restores the component
scale before mask construction. A zero magnitude skips division and returns
the solver's explicit `zero_input` status. The default reference backend is
full SVD. Both fixed-rank alternatives require `target_rank`.

Keep numerical kernels independent from audio I/O so they can be unit-tested on
small deterministic matrices.

The CLI preserves the file rate and averages channels. Its window needs at least
`ceil(n_fft / 2)` input samples. Explicit `mu` applies to the unit-Frobenius
matrix (equivalent original-unit penalty is `mu / scaling_factor` for nonzero
input). Soft-mask epsilon uses restored magnitude raised to the mask power,
so changing waveform gain can change quiet-bin weights.

In `run.json`, `svt_history` contains one diagnostics record per fixed-rank
sweep, including the actual method and coverage even on budget exhaustion.
Full SVT and silence leave this list empty. Elapsed time covers the numerical
pipeline and excludes file I/O. All three backends also compute a dense spectral
norm during nonzero IALM initialization.
