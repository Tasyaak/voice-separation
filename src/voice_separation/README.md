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
- `svd.py` - full-SVD thresholding reference and fixed-rank partial SVT.
- `masks.py` — soft/complementary time-frequency masks.
- `metrics.py` — separation metrics and evaluation helpers.
- `pipeline.py` — end-to-end mixture → vocals/accompaniment workflow, including
  consistent RPCA input scaling, inverse scaling, zero-input handling, backend
  selection, and convergence status (planned `PIPE-01`).

Keep numerical kernels independent from audio I/O so they can be unit-tested on
small deterministic matrices.
