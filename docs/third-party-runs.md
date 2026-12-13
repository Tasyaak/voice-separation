# Third-party reference runs

Commands and results from actual local runs on 2026-12-13. The environment is
the locked `uv` environment (`Python 3.12.16`, NumPy 2.5.5, SciPy 1.18.1) inside
`nix develop`, with `LD_LIBRARY_PATH` pointing at the Nix `libstdc++` so that
the NumPy wheel loads. Audio comes from the bounded datasets under
`data/extracted/`.

These runs prove that the third-party tools install and execute. They are not
separation-quality experiments and must not be reported as such.

## Versions

| Package | Version | Licence |
|---|---|---|
| museval | 0.4.1 | MIT |
| musdb | 0.4.3 | MIT |
| stempeg | 0.2.6 | MIT |
| gammatone | 1.0.3 | BSD-3-Clause |
| librosa | 1.0.1 | ISC |
| dganguli/robust-pca | commit `1d83ffacda8a4c14e4539b160cfea42066765729` | MIT |

## 1. MUSDB18 parsing with `musdb`

```bash
uv run --locked --extra mss python - <<'PY'
import musdb
db = musdb.DB(root="data/extracted/MUSDB18-7-STEMS", is_wav=False)
t = db.tracks[0]
print(t.name, t.subset, t.duration)
print(list(t.targets.keys()))
for k in t.targets:
    print(k, t.targets[k].audio.shape)
PY
```

Result:

```text
tracks: 144   subsets: ['test', 'train']
first track: A Classic Education - NightOwl  train  duration 6.8
targets: vocals, drums, bass, other, accompaniment, linear_mixture
vocals (299880, 2)   drums (299880, 2)   bass (299880, 2)
other (299880, 2)    accompaniment (299880, 2)   linear_mixture (299880, 2)
mixture (299880, 2)
```

Notes:

- `accompaniment` is provided directly by the parser.
- `linear_mixture` exists separately from the encoded `mixture` stream.
- Each target decodes to 6.8 s at 44.1 kHz, stereo.

## 2. BSSEval v4 with `museval`

Reference: vocals from `DSD100subset/Test/005 - Angela Thomas Wade - Milk Cow Blues`.
Estimates: the mixture itself (a known-bad baseline) and the oracle.

```bash
uv run --locked --extra mss python - <<'PY'
import numpy as np, soundfile as sf, museval
from pathlib import Path
root = Path("data/extracted/DSD100subset/DSD100subset")
mix_path = sorted(root.glob("Mixtures/Test/*/mixture.wav"))[0]
src = root/"Sources"/"Test"/mix_path.parent.name
mix, sr = sf.read(mix_path, always_2d=True)
voc, _ = sf.read(src/"vocals.wav", always_2d=True)
refs = voc[None, ...]
for label, est in [("mixture-as-vocal", mix[None, ...]), ("oracle", voc[None, ...])]:
    sdr, isr, sir, sar, _ = museval.metrics.bss_eval(
        refs, est, compute_permutation=False, framewise_filters=True)
    print(label, float(np.mean(sdr)), float(np.mean(sir)), float(np.mean(sar)))
PY
```

Result (mean over frames, dB):

| Estimate | SDR | SIR | SAR |
|---|---:|---:|---:|
| mixture as vocal | -5.279 | inf | -4.390 |
| oracle vocal | inf | inf | 237.178 |

Notes:

- `museval` expects shape `(n_sources, n_samples, n_channels)`. Passing
  `(n_samples, n_sources, n_channels)` produces a misleading `MAX_SOURCES`
  error.
- Silent estimated sources are rejected; use a real estimate or a tiny floor.
- `museval` implements BSSEval v4. Numbers are not interchangeable with
  BSSEval v3 or the source paper's "BSS-EVAL 3.0".

## 3. Independent PCP/ADMM with `dganguli/robust-pca`

Spectrogram of the same DSD mixture, 1024-point Hann window, hop 256, mono
downmix, magnitude.

```bash
uv sync --locked --extra mss
PYTHONPATH=3rd_party/vendor/robust-pca python - <<'PY'
import sys, time
sys.path.insert(0, "3rd_party/vendor/robust-pca")
import numpy as np, soundfile as sf
from r_pca import RobustPCA
# ... build spec as above ...
rpca = RobustPCA(spec.astype(np.float64))
t0 = time.perf_counter()
L, S = rpca.fit(max_iter=200, iter_print=1000)
print(np.linalg.matrix_rank(L), np.count_nonzero(S),
      np.linalg.norm(spec-(L+S))/np.linalg.norm(spec), time.perf_counter()-t0)
PY
```

Result:

```text
spectrogram: (513, 8178)
r_pca ADMM: rank=332 nnz=3278297 rel_residual=2.978e-05 time=414.74s
```

Caveats:

- This is ADMM for the unweighted PCP objective, not IALM and not weighted RPCA.
- 415 s for one 47 s excerpt on CPU. It is a cross-check, not a production path.
- `iter_print=0` raises `ZeroDivisionError`; use a positive value.

## 4. Project IALM on the same spectrogram

For comparison with the project's own solver, 50 sweeps:

```text
spectrogram (513, 8178)
project ialm: stop=max_iterations sweeps=50 rank=38 rel_res=2.597e-02 time=117.30s
```

Caveats:

- Not converged at 50 sweeps; the reference solver needs far more sweeps.
- Rank and residual are not directly comparable to the ADMM output because the
  algorithms and stopping rules differ.
- This is a runtime/behaviour probe, not a quality result.

## 4b. `nussl` reference clone

```bash
make third-party-fetch
git -C 3rd_party/vendor/nussl-rpca rev-parse HEAD
```

Result:

```text
ok   nussl-rpca: 17368d4082c4
17368d4082c4ebffc76462221cf9bcaa595f7ac8
```

`nussl` is archived and its CI targeted Python 3.6-3.8. Only read
`nussl/separation/factorization/rpca.py`; do not install or import it in the
project environment.

## 5. Gammatone filterbank oracle

```bash
uv run --locked --extra reference python - <<'PY'
import gammatone.gtgram as gt
gtgram = gt.gtgram(mono, sr, 0.025, 0.010, 64, 50)
print(gtgram.shape)
PY
```

Result:

```text
gammatone 1.0.3
gtgram (64, 4748)
range 2.567e-05 .. 0.2667
```

Caveats: the package is archived; the paper contradicts itself on the bank size
(16 filters vs 128 channels). Use it as a test oracle, not as the paper's front
end.

## 6. PyPI `rpca` 0.1.6 (PCP/ADMM cross-check)

```bash
uv run --locked --extra reference python -c "from rpca import RobustPCA; RobustPCA(verbose=False).fit(spec)"
```

Result on the first 2,000 frames of the same 513-bin spectrogram:

```text
probe spec (513, 2000)
rpca pypi: rank=512 nnz=3956 rel=2.647e-01 time=158.01s
```

Caveats:

- `rpca` is a scikit-learn-style PCP/ADMM implementation, not IALM.
- It stopped on its own tolerance with a 26% relative residual; this is not a
  converged decomposition.
- 158 s for 513 x 2,000. Do not use it as a production path.

## 7. Local listening demo (RPCA separation)

Reproduce with:

```bash
uv run --locked --all-extras python scripts/make_demo_samples.py
```

This writes 10-second stereo reference clips and mono RPCA estimates under the
Git-ignored `artifacts/samples/` directory, plus a spectrogram figure and a JSON
metrics file. Track: DSD100 `Test/005 - Angela Thomas Wade - Milk Cow Blues`,
excerpt 5.0-15.0 s, 44.1 kHz, STFT 1024/256, 300 IALM sweeps (hit the cap;
residuals 2.7e-5 / 1.4e-5), soft `S/(L+S)` masks.

museval 0.4.1 (BSSEval v4), mean over frames, dB:

| Source | SDR | SIR | SAR |
|---|---:|---:|---:|
| vocals | 0.263 | -2.191 | 9.226 |
| accompaniment | 4.764 | 7.028 | 8.972 |

Runtime: 346 s. This is a listening smoke test, not a tuned result. The crude
soft mask and the unconverged sweep cap both limit quality. Do not copy the
audio into the repository or redistribute it.

## 6. pYIN F0 baseline with `librosa`

```text
librosa 1.0.1
pyin frames (862,) voiced 351 median_f0 73.38 elapsed 8.71 s
```

Caveats: pYIN is not the paper's MELODIA method. It is an explicit baseline.

## Reproduction commands

```bash
make install-mss
make third-party-fetch
make third-party-check
```

The reference clone lands in `3rd_party/vendor/robust-pca/` and is ignored by
Git.
