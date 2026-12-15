# Research Questions and Experiment Plan

**Status.** This is a plan. Every quantitative statement below is a hypothesis or a design target until measured under the protocol in Section 5. The only external result cited is the source paper's report that weighted RPCA performs better than RPCA on ccMixter and DSD100; that result has not been independently reproduced here.

**Related documents.** [`project-description.md`](project-description.md) for the model and [`lean-verification.md`](lean-verification.md) for the formal-verification track.

## 1. Research questions

**RQ1 — Baseline adequacy.** How well does unweighted PCP/RPCA with IALM, full SVD, and soft ratio masks separate singing voice from accompaniment under a fixed single-channel protocol?

**RQ2 — Source-paper reproduction.** Can the weighted RPCA pipeline of Li, Hu & Wang (2023) — gammatone cochleagram, singular-value weights, harmonic/T-F masking, and VAD — be reproduced closely enough to compare against the baseline on the same mixtures?

**RQ3 — SVD approximation fidelity.** For a target rank chosen from the reference decomposition, how much separation quality is lost when full SVD is replaced by truncated or randomized SVD at matched iteration counts and wall-clock budgets?

**RQ4 — Randomized-SVD operating point.** How do oversampling `b` and power iterations `q` affect the approximation error, separation quality, and runtime of the randomized solver? Is there a stable operating region, or does performance depend strongly on the spectrum and the mixture?

**RQ5 — Adaptive rank.** Can a residual-driven adaptive-rank policy — grow the sketch when `||(I - QQ^*)A||` is too large, fall back to full SVD when necessary — match full-SVD quality more reliably than a fixed-rank randomized solver at lower cost?

**RQ6 — Weighted plus accelerated.** Does the source-paper weighting remain beneficial when combined with randomized/adaptive SVD, or does approximation error interact with the weights and masks in a way that erases the benefit?

**RQ7 — Numerical stability.** Which diagnostics (relative decomposition residual, reconstruction error, subspace orthogonality error, rank stability, condition numbers, NaN/Inf counts, seed sensitivity) best predict audible or metric-level degradation?

**RQ8 — Formal verification.** Which exact algebraic components of the pipeline can be proved in Lean 4 with a bounded effort, and do those proofs expose hidden assumptions in the numerical implementation?

## 2. Hypotheses

These are hypotheses, not findings.

- **H1.** On the project's evaluation subset, unweighted PCP will separate some mixtures acceptably but will show characteristic failures on percussive content and on repeated vocal phrases, consistent with the model limitations.
- **H2.** The source-paper weighted pipeline will outperform the unweighted baseline on the same mixtures, but the margin will depend on dataset, pitch-estimation quality, and parameter tuning.
- **H3.** For a target rank that captures the components above the SVT threshold, randomized SVD with sufficient oversampling and at least one power iteration will stay within a pre-registered quality tolerance of full SVD on most mixtures, at lower SVD cost.
- **H4.** Fixed-rank randomized SVD will fail more often than adaptive rank when the effective rank grows during IALM iterations; the failure mode will be visible in the residual and in the separation metrics.
- **H5.** Power iterations will improve approximation quality most strongly when the spectrum decays slowly and oversampling is small; the benefit will diminish with additional iterations.
- **H6.** Weighted RPCA plus accelerated SVD will retain most of the weighted method's quality advantage only if the adaptive rank is conservative enough; aggressive truncation may remove low-energy vocal components that the weights were designed to preserve.
- **H7.** Float32 will increase residual and orthogonality errors relative to Float64, but the effect on separation metrics may be small; this must be measured, not assumed.
- **H8.** Lean proofs of mask complementarity and scalar soft-thresholding are feasible early; matrix SVD/nuclear-norm proofs depend on Mathlib inventory and may need to be restricted to diagonal or symmetric cases.

## 3. Evaluation dimensions

### 3.1 Separation quality

Pinned hierarchy (see `docs/sota.md` for definitions and motivation):

- **SDR** (source-to-distortion ratio), dB — primary metric.
- **SIR** (source-to-interference ratio), dB — diagnostic for accompaniment
  leakage.
- **SAR** (source-to-artifact ratio), dB — diagnostic for reconstruction and
  musical-noise artifacts.
- **NSDR** (normalized SDR), dB — improvement over the mixture baseline, for
  comparability with the source paper's metric set.
- **SI-SDR** (scale-invariant SDR), dB — whole-signal cross-check only; not a
  substitute for BSSEval SDR.
- **GNSDR** — only when comparing with MIR-1K papers.
- Not reported for this mono project: ISR, MDX `nSDR`, `uSDR`, `cSDR`.

Also recorded: mask energy ratios and vocal-presence recall in voiced frames.

Report per-track values, means, medians, and confidence intervals. Do not report only a single aggregate mean. Keep the evaluation toolkit and version fixed across all variants.

### 3.2 Runtime and cost

- SVD time per iteration and total SVD time.
- Total wall-clock time to a fixed stopping criterion.
- Iteration count to convergence.
- Scaling in `m`, `n`, target rank `r`, oversampling `b`, and power iterations `q`.
- Peak memory for the sketch and for full SVD.
- Speedup relative to full SVD at matched quality, not only at matched rank.

Use warm-up runs, repeated measurements, and report medians with dispersion. Record hardware, BLAS/LAPACK versions, thread count, and precision.

### 3.3 Numerical stability

- Relative decomposition residual `||M - L - S||_F / ||M||_F`.
- Relative reconstruction error `||UΣV^* - A||_F / ||A||_F` for the SVD backend.
- Subspace orthogonality error `||Q^*Q - I||_F`.
- Estimated rank and its variation across iterations and seeds.
- Condition numbers of the sketched matrices, where meaningful.
- NaN/Inf counts and mask-range violations (`W_v` outside `[0,1]`).
- Sensitivity to random seed, oversampling, power iterations, and Float32 vs Float64.

### 3.4 Reproducibility and protocol validity

- Fixed dataset split and fixed preprocessing.
- Fixed STFT/cochleagram parameters within a comparison.
- Fixed `λ`, mask exponent `p`, and stopping tolerances within a comparison unless they are the ablation variable.
- Reference full-SVD run for every mixture used in an approximation study.
- Paired comparisons on identical mixtures; report failures, not only successes.
- Pre-register the quality tolerance used to call an accelerated run "equivalent enough."

### 3.5 Formal verification

- No `sorry` in merged proofs.
- Approved-axiom audit passes.
- Every formal statement has explicit hypotheses and a documented relation to the numerical code.
- No claim that Lean verifies floating-point audio quality.

## 4. Experiment matrix

The matrix separates the baseline, the source-paper method, and the proposed extensions. "Full SVD" is the reference backend; "truncated" means leading-rank only; "randomized" means the Halko–Martinsson–Tropp sketch with oversampling and optional power iterations.

| ID | Configuration | SVD backend | Rank policy | Weighting / front end | Primary question | Main measures | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E0 | PCP + IALM, soft mask | Full dense SVD | Full / fixed by threshold | Unweighted, STFT magnitude | RQ1 baseline | SDR, SAR, NSDR, runtime, residual | Planned |
| E1 | PCP + IALM, soft mask | Truncated SVD | Top `r` from reference spectrum | Unweighted, STFT magnitude | RQ3 truncation loss | Quality vs `r`; SVD time; tail energy | Planned |
| E2 | PCP + IALM, soft mask | Randomized SVD | Fixed `r`, oversampling `b`, `q = 0` | Unweighted, STFT magnitude | RQ3, RQ4 | Quality, approximation error, runtime | Planned |
| E3 | PCP + IALM, soft mask | Randomized SVD + power iterations | Fixed `r`, `b`, `q ∈ {1,2,4}` | Unweighted, STFT magnitude | RQ4 | Quality/runtime trade-off; subspace error | Planned |
| E4 | PCP + IALM, soft mask | Adaptive randomized SVD | Residual-driven growth; full-SVD fallback | Unweighted, STFT magnitude | RQ5 | Quality, residual, rank trajectory, fallbacks | Planned |
| E5 | WRPCA, source-paper pipeline | Full dense SVD | Weighted SVT | Gammatone/cochleagram, harmonic + T-F mask, VAD | RQ2 reproduction | SDR, SAR, NSDR, runtime | Planned |
| E6 | WRPCA + accelerated SVD | Randomized / adaptive | Residual-driven; weighted threshold | Gammatone/cochleagram, harmonic + T-F mask, VAD | RQ6 | Quality vs E5; runtime; residual | Planned |
| E7 | WRPCA ablations | Full SVD (control) | Weighted SVT | STFT vs cochleagram; mask on/off; VAD on/off; weights on/off | Attribution | Quality deltas; parameter sensitivity | Planned |
| E8 | Numerical stability sweep | Full / randomized | Fixed and adaptive | Baseline and WRPCA | RQ7 | Residual, orthogonality, rank, NaN/Inf, Float32/64 | Planned |
| E9 | Lean 4 proof track | — | — | Exact algebra | RQ8 | `make lean`, `#print axioms`, audit | Scaffold exists; expansion planned, A-owned |

### 4.1 Mandatory controls

- E0 and E5 are the anchors. Every accelerated run is compared to the corresponding anchor on the same mixtures.
- E2/E3/E4 use the same target rank definition as E1. Report both the requested rank and the effective rank.
- Full SVD is run on the same matrix and at the same iteration where possible. If full SVD is too expensive, use a reduced but documented subset; do not compare against a different matrix.
- Weighted and unweighted comparisons must use the same masks, front end, and stopping rule when the research question is about weighting alone.
- Random seeds are fixed and reported. Seed sensitivity is measured, not hidden by averaging.

## 5. Protocol

1. **Data.** Use ccMixter and DSD100 as in the source paper, subject to license and availability. Document the exact tracks, excerpts, and split. If only a subset is practical, state the selection rule and report per-track results.
2. **Preprocessing.** Downmix to single channel, resample to a fixed rate, and fix STFT/cochleagram parameters. Store the parameters in a configuration file. Use the common input-scaling and inverse-scaling convention in the [pipeline description](project-description.md#24-end-to-end-separation-pipeline-pipe-01); record scaling factors and effective penalty units.
3. **Reference decomposition.** Run full-SVD PCP on each selected mixture to obtain the reference singular spectrum, residual trajectory, and quality. Save the singular values and iteration diagnostics.
4. **Approximation study.** For each target rank, run truncated, randomized, and adaptive variants from identical initializations. Record approximation error before masking, not only final audio metrics.
5. **Masking and reconstruction.** Use identical mask exponent, epsilon, and ISTFT settings across variants. Verify `W_v + W_a = 1` numerically and check mixture consistency.
6. **Weighted pipeline.** Reproduce the source-paper front end and masks as closely as the available description and code allow. Record every deviation from the paper.
Before final held-out evaluation, use a small predefined validation-only study (`TUNE-01`) to select and freeze settings. Compare changes to the IALM penalty or initialization separately from SVD changes, at comparable accuracy; report iteration count, total runtime, and convergence status. A new penalty policy is optional. Preliminary development benchmarks may run before all variants are ready.

7. **Statistics.** Report per-track results and paired differences. Use confidence intervals and a pre-declared significance procedure; do not select the best seed or the best track.
8. **Artifacts.** Save configurations, seeds, logs, singular-value traces, residual traces, and metric tables. Runtime claims require a reproducible benchmark script.

## 6. Lean verification item

The formal track is deliberately bounded. An initial `proofs/` scaffold already contains four integer-model scalar theorems (zero-threshold identity, residual criterion, complementary weights, and mixture preservation) with a local audit. The expansion targets exact statements such as:

- scalar soft-thresholding is the minimizer of `½(y - x)² + τ|y|` and is nonexpansive;
- complementary masks sum to one and reconstruct the observed complex STFT mixture;
- decomposition invariants (`L + S = M`, support/rank bounds) and their immediate consequences;
- deterministic projection identities used by randomized SVD, such as `A = QQ^*A + (I - QQ^*)A` for orthonormal `Q`.

Nuclear-norm and SVT statements are conditional on a documented Mathlib inventory. Convergence statements are limited to explicitly stated toy assumptions; IALM global convergence is not assumed. See [`lean-verification.md`](lean-verification.md).

## 7. Deliverables

- A reproducible experiment configuration and runner.
- A results table covering E0–E8 with per-track and aggregate metrics.
- An SVD-approximation diagnostic report (spectrum, residual, rank, runtime).
- A written comparison of baseline, source-paper method, and proposed extensions.
- The Lean proof inventory, audit log, and CI status for E9.
- An explicit list of deviations from Li, Hu & Wang (2023).
