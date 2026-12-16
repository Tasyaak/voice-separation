# EXP-2026-12-16-bench-01

Controlled BENCH-01 benchmark on six held-out MUSDB18 test clips with the
current `main` pipeline plus opt-in row-scaling/input-normalization arms.

- Pre-run protocol: [protocol.md](protocol.md)
- Report: [docs/bench-01.md](../../docs/bench-01.md)
- Raw artifacts: [manifest.json](manifest.json),
  [per_track.json](per_track.json), [summary.json](summary.json),
  [integrity.json](integrity.json)

Run from a clean checkout with the pinned archive under `data/raw/` and one
pinned CPU core:

```bash
export PYTHONPATH="$PWD/src"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
taskset -c 0 .venv/bin/python scripts/run_bench_01.py \
  --output artifacts/EXP-2026-12-16-bench-01-replay
```

The script refuses to overwrite an existing output directory. It records
commit/dirty state, archive hash, selected members, software versions, timing,
SVD timing, peak RSS, convergence status, numerical residuals, and separation
metrics. The benchmark manifest records clean commit `730e26e` and `dirty:
false`.
