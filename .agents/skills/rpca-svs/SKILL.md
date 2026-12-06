---
name: rpca-svs
description: "Use when implementing, modifying, or validating magnitude-spectrogram robust PCA for singing voice separation: IALM, singular value thresholding, soft thresholding, weighted RPCA, vocal/accompaniment masks, and ISTFT reconstruction. Covers mathematical invariants, edge cases, and tests."
---

# Magnitude-spectrogram RPCA for singing voice separation

Reference: Li, Hu & Wang (2023), DOI 10.3390/s23063015. Load this skill when
the task touches the RPCA core, masks, spectrogram features, or reconstruction.
Confirm every paper-specific parameter and equation against the PDF before
encoding it; mark unchecked items `[verify]`.

## Trigger conditions

- Implementing or changing RPCA/PCP, IALM, SVT, or soft thresholding.
- Implementing weighted RPCA, reweighting, or weighted nuclear norms.
- Converting a magnitude spectrogram into vocal/accompaniment estimates.
- Adding or fixing STFT/ISTFT, masks, or reconstruction.
- Debugging non-convergence, NaNs, wrong shapes, or implausible separation.

Not for: choosing a randomized SVD backend (use `numerical-svd`), dataset and
metric design (use `audio-separation-evaluation`), or report formatting.

## Inputs and preconditions

- Signal model and STFT parameters: sample rate, `n_fft`, `hop_length`,
  `win_length`, window, `center`. Record them in the run config.
- Matrix orientation: fix it once, e.g. magnitude `M` of shape `(F, T)` with
  `F = n_fft // 2 + 1`. Document whether the code uses `(F, T)` or `(T, F)`.
- Dtype: float64 for reference/numerical tests; float32 only after checking
  threshold sensitivity. Record the choice.
- For weighted RPCA: the exact objective from the paper, the weight definition,
  and whether reweighting is iterative. Do not guess.

## Mathematical core

PCP / RPCA:

```text
minimize  ||L||_* + lambda * ||S||_1
subject to  L + S = M
```

`L` is the low-rank accompaniment proxy, `S` the sparse vocal proxy. Typical
`lambda = 1 / sqrt(max(F, T))`; this is a common default, not a universal law.
`[verify]` the paper's value and whether it uses `F`, `T`, or a different scale.

IALM (inexact augmented Lagrange multiplier):

```text
L <- SVT(M - S + Y/mu, 1/mu)
S <- soft(M - L + Y/mu, lambda/mu)
Y <- Y + mu * (M - L - S)
mu <- min(rho * mu, mu_max)
```

where

```text
SVT(X, tau) = U diag(max(sigma_i - tau, 0)) V^T
soft(x, tau) = sign(x) * max(|x| - tau, 0)
```

Initialize `Y = 0`, `S = 0`, `mu > 0`, `rho > 1`; confirm `mu_0`, `rho`,
`mu_max`, and stopping tolerances from the paper or a cited reference.
`[verify]` Do not silently copy hyperparameters from a blog.

Stopping: require the relative reconstruction residual and a change criterion,
for example

```text
||M - L - S||_F / ||M||_F <= tol_residual
and
mu * ||S_new - S_old||_F / ||M||_F <= tol_change   (confirm form)
```

Record every criterion and report the final residual. IALM is not guaranteed
to converge in finitely many iterations for every input; cap iterations and
surface the reason for stopping.

## Workflow

1. Read the paper's method section and pin down: objective, `lambda`, weight
   construction, initialization, stopping rule, mask formula, and STFT
   settings. Mark unconfirmed choices `[verify]`.
2. Implement the linear algebra on synthetic matrices first, independent of
   audio. Verify SVT and soft thresholding in isolation.
3. Implement IALM with explicit iteration records: objective terms, residual,
   step sizes, rank of `L`, sparsity of `S`, and termination reason.
4. Add the STFT front-end and magnitude extraction. Keep one function that
   returns `M` and the mixture phase `Phi`, with parameters recorded.
5. Implement masks and reconstruction as a separate stage. Do not bury them
   inside the IALM loop.
6. Add weighted RPCA only after the unweighted path is correct and tested.
7. Validate with the invariants below, then hand off the output contract
   (shapes, dtype, units, mask definition) to evaluation and integration.

## Weighted RPCA: caveats

- Weighted L1 `lambda * ||W ⊙ S||_1` has the elementwise update
  `S <- soft(M - L + Y/mu, lambda * W / mu)` for nonnegative `W`. Zero weights
  mean no sparsity penalty on those entries; make the behaviour explicit and
  test it.
- A weighted nuclear norm is not optimized by plain scalar SVT for arbitrary
  weights. If the paper uses weighted nuclear norm / reweighted RPCA, implement
  the corresponding weighted singular-value shrinkage or a documented solver.
  Do not claim optimality for a different objective.
- Weights that depend on `L` or `S` make the problem nonconvex/reweighted.
  State the update order, the number of reweighting rounds, and the stopping
  rule. Convergence guarantees from convex PCP do not automatically carry over.
- Tune weights on validation only. Never select weights on the test split.
- Invariant: with all weights equal to 1, the weighted solver must match the
  unweighted solver within a recorded tolerance, starting from the same state.

## Magnitude, masks, and phase warnings

`|V + A| != |V| + |A|` in general. A magnitude spectrogram is not additive
across sources because the mixture phase is a single phase per time-frequency
bin and source phases differ. Treating `L` and `S` as source magnitudes is an
approximation, not a physical identity.

Recommended post-processing:

```text
Mv = S^p / (S^p + L^p + eps)
Ma = 1 - Mv
V_hat = Mv * M * exp(1j * Phi)
A_hat = Ma * M * exp(1j * Phi)
```

with nonnegative `L, S` after an explicit, documented clipping step; `p` and
`eps` are `[verify]` against the paper/experiments. The mask is a heuristic
built from the RPCA components, not part of the PCP objective.

Correct partition property: if `Mv + Ma = 1` and both use the **same mixture
phase** `Phi`, then

```text
istft(V_hat) + istft(A_hat) ~= istft(M * exp(1j * Phi)) ~= x
```

up to STFT/ISTFT numerical error. This validates complementarity of the
masks, not separation quality. Do not claim that `L` and `S` sum to the
mixture in the time domain, and do not assign independent phases to `V` and
`A` and expect them to sum to `x`.

Soft masks can leak, suppress, or distort; hard masks can introduce musical
noise. Record the mask type and parameters. Consider a small floor/ceiling and
state whether it preserves the partition invariant.

## ISTFT requirements

- Use the same `n_fft`, `hop_length`, `win_length`, window, `center`, and
  padding convention as the forward STFT.
- Pass `length=len(x)` or trim/pad explicitly; assert the output length.
- Check the window satisfies COLA for the chosen hop, or use an implementation
  that normalizes overlap-add correctly.
- Keep the mixture phase from the **original** complex STFT aligned with the
  magnitude matrix. Do not recompute STFT after modifying `M` without also
  tracking the phase and frame alignment.
- Resynthesize `V_hat` and `A_hat` separately for component metrics; for the
  mixture-roundtrip test, sum the complex masked spectra or the time-domain
  components consistently.

## Validation invariants

Run these on small synthetic cases and at least one real excerpt:

1. `SVT` on a diagonal matrix returns `max(sigma_i - tau, 0)` exactly.
2. Soft threshold returns exactly zero for `|x| <= tau`.
3. IALM final relative residual `||M - L - S||_F / ||M||_F` is below the
   configured tolerance or the iteration cap is reported with a reason.
4. No NaN or Inf in `L`, `S`, masks, or reconstructed audio.
5. `Mv` is finite and within `[0, 1]` (allowing a documented epsilon); for the
   complementary variant, `max|Mv + Ma - 1|` is below tolerance.
6. Masked complex spectra partition the mixture: the partition identity above
   holds within a recorded tolerance.
7. Plain STFT/ISTFT roundtrip of `x` has small relative error for the chosen
   parameters (record the observed value; do not assume a universal bound).
8. Singular values below the SVT threshold are exactly zeroed in the output.
9. Uniform weighted RPCA matches unweighted RPCA within tolerance.
10. Same seed and inputs produce identical outputs for deterministic paths.
11. Shapes and orientation are asserted at every public boundary.
12. Objective terms are finite and the final values are logged.

For synthetic PCP, use a known low-rank plus sparse matrix and report recovery
residual and support/rank error as diagnostics. Exact recovery is only
expected under favorable incoherence/sparsity conditions; do not turn a lucky
example into a general claim.

## Test checklist

- `test_svt_diagonal`, `test_svt_rank_deficient`, `test_svt_zero`
- `test_soft_threshold_exact`, `test_soft_threshold_vectorized`
- `test_ialm_synthetic_recovery` with recorded residual and iteration count
- `test_ialm_stops_on_tolerance`, `test_ialm_hits_cap`
- optional `test_ialm_matches_reference` on a tiny matrix (e.g. a convex solver)
- `test_uniform_weights_equal_unweighted`
- `test_zero_weight_behaviour`
- `test_masks_bounds_and_complement`
- `test_istft_roundtrip`
- `test_mask_partition_identity`
- `test_shapes_F_gt_T_and_T_gt_F`
- `test_zero_and_constant_inputs`
- `test_no_nan`, `test_deterministic`
- Regression test with fixed small audio and recorded checksums/residuals

Keep numerical tests fast enough for CI. Put long audio/benchmark tests behind
a marker and record hardware.

## Common failure modes

- Wrong magnitude/phase frame alignment after padding or trimming.
- Using `L` and `S` directly as time-domain sources with unrelated phases.
- Forgetting `1/mu` in SVT or `lambda/mu` in soft thresholding.
- Reusing `mu` incorrectly, or updating `Y` before `L`/`S` (check the variant).
- Inconsistent matrix orientation between decomposition and mask code.
- Treating magnitude `M` as complex and losing the phase.
- Clipping negative `L`/`S` without recording that the PCP objective changed.
- Reporting a low residual while the mask destroys the reconstruction.
- Tuning `lambda`, mask power, or thresholds on test audio.

## Outputs

- Configuration record: STFT parameters, matrix orientation, dtype, `lambda`,
  IALM parameters, stopping tolerances, mask formula, clipping policy.
- Per-iteration log or a compact summary: residual, rank, sparsity, runtime,
  termination reason.
- Decomposition artifact plus masks/reconstructions with documented shapes.
- Tests covering the invariants above, with commands to run them.
- A handoff note listing any `[verify]` items and observed tolerances.

## Definition of done

- Paper-specific choices are cited or marked `[verify]`.
- Unit tests for SVT, soft thresholding, IALM, masks, and ISTFT pass.
- Synthetic recovery and one real-excerpt smoke test have recorded results.
- The partition/roundtrip invariant is tested and its tolerance documented.
- Weighted and unweighted equivalence is tested when weighted RPCA exists.
- No unresolved NaNs, shape mismatches, or silent iteration-cap exits.
- Output contract is documented for the evaluation and integration owners.
