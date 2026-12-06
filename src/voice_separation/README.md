# Package layout

Planned modules:

- `stft.py` — STFT/ISTFT and magnitude-spectrogram utilities.
- `rpca.py` — classical IALM/RPCA with full SVT.
- `weighted_rpca.py` — weighted low-rank penalty and paper-specific extensions.
- `svd.py` — full, partial, randomized, and adaptive-rank SVD backends.
- `masks.py` — soft/complementary time-frequency masks.
- `metrics.py` — separation metrics and evaluation helpers.
- `pipeline.py` — end-to-end mixture → vocals/accompaniment workflow.

Keep numerical kernels independent from audio I/O so they can be unit-tested on
small deterministic matrices.
