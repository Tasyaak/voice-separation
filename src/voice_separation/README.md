# Package layout

The classical matrix solver is available as `voice_separation.rpca.ialm`.
Its interface, numerical conventions, acceptance evidence and Windows reproduction
commands are in the [RPCA-01 baseline notes](../../docs/rpca-01.md).

The weighted low-rank penalty is available as
`voice_separation.weighted_rpca.weighted_ialm`, with the single proximal step
in `weighted_svt`. Equations, fixed-weight and inverse-singular weighting
modes, paper deviations, and nonconvexity caveats are in the
[WRPCA-01 notes](../../docs/wrpca-01.md).

Package modules (including planned work)

- `stft.py` — STFT/ISTFT and magnitude-spectrogram utilities.
- `rpca.py` — classical IALM/RPCA with full SVT.
- `weighted_rpca.py` — weighted low-rank penalty, fixed weights, and the
  paper's inverse singular-value reweighting.
- `svd.py` - full-SVD thresholding reference. Partial, randomized, and adaptive backends are planned.
- `masks.py` — soft/complementary time-frequency masks.
- `metrics.py` — separation metrics and evaluation helpers.
- `pipeline.py` — end-to-end mixture → vocals/accompaniment workflow, including
  consistent RPCA input scaling, inverse scaling, zero-input handling, backend
  selection, and convergence status (planned `PIPE-01`).

Keep numerical kernels independent from audio I/O so they can be unit-tested on
small deterministic matrices.
