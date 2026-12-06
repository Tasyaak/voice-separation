---
name: numerical-svd
description: "Use when selecting, implementing, validating, or benchmarking full, truncated, randomized, or adaptive-rank SVD inside RPCA/SVT. Covers rank sampling, oversampling, power iterations, residual and conditioning checks, fallback paths, reproducibility, and fair performance comparisons."
---

# Numerical SVD for RPCA/SVT

Load this skill when the task involves computing singular values/vectors for
RPCA, singular value thresholding, low-rank approximation, rank selection, or
performance comparisons. The RPCA objective and masks are covered by
`rpca-svs`.

## Trigger conditions

- Choosing between full SVD, truncated SVD, and randomized SVD.
- Implementing randomized range finding, power iterations, or block sampling.
- Choosing `k`, oversampling, power iterations, or an adaptive rank.
- Debugging inaccurate reconstruction, missed singular values, or slow SVD.
- Writing SVD benchmarks or reporting speed/memory claims.
- Adding a fallback when a fast path fails.

## Decision guide

| Situation | Default | Notes |
| --- | --- | --- |
| Small dense matrix, tests/reference | Full SVD | `numpy.linalg.svd(..., full_matrices=False)` |
| Top `k` singular triplets, moderate size | Truncated (Lanczos/ARPACK) | Watch clustered/zero singular values |
| Large matrix, approximate top subspace, SVT | Randomized SVD with oversampling + power iterations | Validate residual and threshold margin |
| Rank unknown, SVT threshold known | Adaptive: randomized with a probe rank, extend while `sigma > tau` | Fallback if boundary is unresolved |
| Need exactness for a reference result | Full SVD or high-accuracy truncated SVD | Randomized is not an exact reference |

Record which path produced every reported number.

## Definitions and API contract

Fix one convention and use it everywhere:

```text
A = U @ diag(s) @ Vt
A: m x n, U: m x r, s: r, Vt: r x n
r = min(m, n) for full economy SVD; r = k for truncated/randomized
```

Return singular values sorted descending. State whether `U`/`Vt` columns/rows
correspond to `s`. For SVT, `tau` is the shrinkage threshold and only singular
values above `tau` survive.

## Workflow

1. State the required output: values only, top-`k` triplets, full basis, or a
   decomposition suitable for `SVT(A, tau)`. This determines accuracy needs.
2. Determine the target rank or threshold:
   - SVT: `k` must cover every `sigma_i > tau`; verify the next value is below
     `tau` with a margin.
   - Energy: choose the smallest `k` with tail energy below tolerance.
   - Fixed research comparison: use the same `k`/tolerance for every method.
3. Implement/select the backend.
4. Check residual, orthonormality, threshold boundary, and conditioning.
5. If any check fails, invoke the documented fallback and record why.
6. Benchmark only after correctness, on a fixed input and environment.

## Randomized SVD

Reference algorithm for target rank `k`, oversampling `p`, power iterations
`q`:

```text
Omega = RNG.normal(size=(n, k + p))        # or a structured sampler
Y = A @ Omega
for i in range(q):
    Q, _ = qr(Y)
    Z = A.T @ Q
    Qz, _ = qr(Z)
    Y = A @ Qz
Q, _ = qr(Y)
B = Q.T @ A
Ub, s, Vt = svd(B, full_matrices=False)
U = Q @ Ub
return U[:, :k], s[:k], Vt[:k, :]
```

Implementation requirements:

- Use QR (or another well-conditioned orthonormalization) at each stage;
  avoid forming `A @ A.T` or normal equations.
- Reorthonormalize after power iterations; loss of orthogonality corrupts the
  subspace.
- Seed the RNG explicitly and record the seed and sampler.
- Defaults such as `p = 5..10` and `q = 1..4` are starting points, not
  guarantees. `[verify]` any paper-specific choice.
- Gaussian sampling is simple; subsampled randomized Hadamard/DFT transforms
  can reduce cost but require dimension/structure checks. Do not silently
  swap samplers between methods being compared.
- For sparse `A`, avoid densifying; use sparse-aware products or document the
  conversion cost.
- Memory: `Q` is `m x (k+p)` and `B` is `(k+p) x n`; account for both plus
  copies. This is often the practical advantage over full SVD.

Accuracy is data-dependent: randomized SVD is accurate when the tail decays
and power iterations separate the top subspace. It is not an exact algorithm
and its error bound must be checked, not assumed.

## Rank sampling and adaptive rank

Use a probe rank `k_probe` with oversampling, then decide:

- **Threshold rule (SVT):** let `r = count(s > tau)`. Accept `r` only if the
  returned tail is certified below `tau` with margin, e.g.
  `s[r] <= tau * (1 - margin)` or an explicit residual bound. If the boundary
  falls inside the probe block or `r == k_probe`, increase `k_probe` and rerun
  or fall back.
- **Energy rule:** accept the smallest `k` with
  `sum_{i>k} s_i^2 <= tol * sum_i s_i^2`, provided the tail was actually
  sampled. A truncated SVD that never sees the tail cannot certify it.
- **Stability rule:** stop increasing `k` when the selected rank is stable
  across seeds/power iterations and the residual is below tolerance.

Record the rule, tolerance, probe size, and final rank. Adaptive rank must not
be tuned on the test split.

## Residual and conditioning checks

For a computed rank-`k` approximation:

```text
rel_residual = ||A - U_k diag(s_k) Vt_k||_F / ||A||_F
range_residual = ||A @ Vt_k.T - U_k diag(s_k)||_F / ||A||_F
orthogonality = ||Q.T @ Q - I||_F
```

Checks:

- Compare the top singular values against full SVD on small matrices.
- Verify `rel_residual` against the configured tolerance, not just "looks
  small".
- Confirm `sigma_k > tau` and `sigma_{k+1} <= tau` when using SVT, with a
  margin; otherwise the threshold decision is unreliable.
- Check condition number `sigma_max / sigma_min` for the retained subspace.
  Near-rank-deficient or clustered spectra need more oversampling/power
  iterations or a fallback.
- Check for NaN/Inf, negative/unsorted singular values, wrong shapes, and
  non-orthonormal bases.
- For float32, compare against float64 on a sample; threshold crossings are
  sensitive near `tau`.
- For iterative IALM, an approximate SVT can change convergence. Test that the
  outer residual still decreases and record the SVD tolerance used.

## Fallback policy

Fallback is required when:

- randomized/truncated residual exceeds tolerance;
- the rank/threshold boundary is unresolved after extending;
- the solver fails to converge or returns fewer than `k` values;
- NaN/Inf or severe orthogonality loss appears;
- the matrix is small enough that full SVD is cheap and exact.

Order: full SVD (if affordable) -> high-accuracy truncated solver -> retry
randomized with larger `p`/`q`/`k_probe` -> fail loudly with diagnostics.
Always record the fallback reason and the cost. Do not silently return a
lower-accuracy result under a label that implies exactness.

## Reproducibility

Record:

- matrix dimensions, dtype, sparsity/structure, and checksum or generation
  seed;
- backend and version (`numpy`, `scipy`, LAPACK/BLAS);
- target rank, oversampling, power iterations, sampler, RNG and seed;
- thresholds/tolerances and fallback decisions;
- thread counts (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`,
  `MKL_NUM_THREADS`), device, and CPU/GPU model.

Same input, seed, and environment should produce the same result. Randomized
routines may still differ across BLAS/thread configurations; report the
environment rather than promising bitwise identity.

## Benchmark fairness

- Hold the matrix, dtype, target rank or accuracy tolerance, and downstream
  operation fixed across methods. Do not compare a rank-10 approximation with
  a full SVD and call the difference a pure speedup.
- Warm up, run multiple repeats, and report median plus spread (IQR or
  min/max). Include setup and decomposition time; separately report
  downstream mask/ISTFT time if relevant.
- Validate accuracy and residual **inside** the benchmark loop; a fast wrong
  answer is not a win.
- Control threads and affinity, or report them. Do not mix GPU and CPU timings.
- Measure peak memory with a tool appropriate to the language/runtime
  (`resource.getrusage(...).ru_maxrss` for process peak; `tracemalloc` for
  Python allocations only). State what is measured.
- Report hardware, BLAS backend, OS, package versions, and git commit.
- Use a fixed benchmark manifest and store raw timings, not only summary
  numbers.
- Report speedup with an accuracy statement, e.g. "2.1x median speedup at
  relative residual <= 1e-3 on this machine", not "2.1x faster" alone.

## Test checklist

- `test_full_vs_reference` on small random matrices
- `test_singular_values_sorted_and_shapes`
- `test_randomized_matches_full_topk` on decaying spectra
- `test_randomized_power_iterations_improve_residual` (expected on a designed
  spectrum; assert the measured direction, not a universal law)
- `test_orthonormality_of_Q`
- `test_rank_deficient_and_zero_matrix`
- `test_k_equals_min_dimension`
- `test_threshold_boundary_detection`
- `test_adaptive_rank_extends_when_tail_unresolved`
- `test_fallback_trigger`
- `test_seed_reproducibility`
- `test_float32_vs_float64_threshold_sensitivity`
- benchmark smoke test with a tiny matrix, excluded from normal CI if slow

## Outputs

- SVD backend selected, with the reason and accuracy target.
- Decomposition plus singular values and the residual/orthogonality metrics.
- Adaptive-rank log: probe sizes, boundary checks, final rank.
- Fallback events with cause and cost.
- Benchmark manifest, raw timings, environment, and accuracy per run.

## Definition of done

- The required rank/threshold is covered with a verified margin, or fallback
  was invoked and logged.
- Residual and orthogonality checks pass at the stated tolerance.
- Accuracy was compared against a trusted reference on small cases.
- Seed, sampler, backend, threads, and versions are recorded.
- Benchmarks compare equal-accuracy/equal-rank outputs and report dispersion.
- Any paper-specific rank/oversampling choice is marked `[verify]` until
  confirmed.
