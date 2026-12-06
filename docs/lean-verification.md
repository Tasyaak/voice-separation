# Lean 4 Verification Track

**Owner:** A (primary). One other team member reviews proof statements and the audit configuration. The empirical team supplies definitions, test cases, and the correspondence between formal objects and code.

**Status:** an initial Lean 4 scaffold exists under `proofs/`; `make lean` builds it and runs the audit. It currently proves four small integer-model scalar facts (Section 2.1). The broader matrix/SVT/convergence track is proposed and has not been formalized. Mathlib API availability is not assumed.

**Related documents.** [`project-description.md`](project-description.md), [`research-questions.md`](research-questions.md).

## 1. Purpose and boundaries

The track has three purposes:

1. Make the exact mathematical assumptions behind the separation pipeline explicit.
2. Prove small, reusable algebraic facts that the implementation relies on.
3. Prevent overclaiming: a proof about exact real arithmetic must not be presented as a proof about floating-point audio code or about the full PCP recovery theorem.

The track is **not**:

- a proof of the PCP exact-recovery theorem;
- a proof of IALM global convergence;
- a verification of the STFT/ISTFT implementation, the gammatone filterbank, or pitch tracking;
- a proof of separation quality on audio data;
- a verified IEEE-754 floating-point development.

Those are separate research programs. The initial target is a small, honest kernel of definitions and lemmas with an auditable build.

## 2. Current scaffold and proof candidates

### 2.1 Current scaffold (`proofs/`)

The existing `proofs/` project deliberately uses integer arithmetic (`Int`) for a small trusted scalar model. `proofs/VoiceSeparation/Scalar.lean` defines soft-thresholding, the decomposition residual, complementary scalar weights, and scalar vocal/accompaniment estimates. The following theorems build and pass the audit:

- `softThreshold_zero` — zero-threshold scalar soft thresholding is the identity;
- `residual_eq_zero_iff` — the scalar residual is zero exactly when `m = l + s`;
- `weights_sum_to_one` — complementary scalar weights sum to one;
- `estimates_sum_to_mixture` — complementary scalar masks preserve the mixture exactly.

The audit currently reports only `propext`, `Quot.sound`, and (for one theorem) `Classical.choice`. These are statements about an exact integer model. They do not cover real-valued minimization, matrices, SVD, nuclear norms, convergence, or floating-point behavior.

### 2.2 Broader candidates

Each candidate is stated informally. The Lean statement must make all hypotheses explicit. Difficulty is an estimate, not a promise.

| ID | Candidate | Informal exact statement | Dependencies and risks | Initial decision |
| --- | --- | --- | --- | --- |
| L1 | Scalar soft-thresholding | For `τ ≥ 0`, `T_τ(x) = sign(x) max(abs(x) - τ, 0)` minimizes `y ↦ ½(y - x)² + τ·abs(y)`; `T_τ` is odd, `abs(T_τ(x)) ≤ abs(x)`, and `T_τ` is nonexpansive. | Elementary real analysis. Low risk. | In scope, first proof. |
| L2 | Complementary masks | For pointwise masks with `0 ≤ W_v ≤ 1` and `W_a = 1 - W_v`, the masks are complementary and `W_v ⊙ X + W_a ⊙ X = X`. | Finite index types and pointwise matrix algebra. Low risk. | In scope. |
| L3 | Mixture consistency after ISTFT | Under explicit perfect-reconstruction/window assumptions, a linear ISTFT maps the complementary complex-STFT sum back to the observed waveform. | Requires a precise STFT/ISTFT model, boundary handling, and window assumptions. Medium risk; the signal-processing model may be larger than the proof. | In scope only after the STFT model is fixed. |
| L4 | Decomposition invariants | For `L + S = M`, prove immediate consequences such as `L = M` when `S = 0`, support inclusions, and rank/nonzero-count bounds under stated definitions. No uniqueness claim. | Needs rank and support definitions. Mathlib matrix rank/support API must be inventoried; otherwise define from first principles. | In scope, limited to immediate consequences. |
| L5 | Nuclear norm basics | If a singular-value API is available, define `‖A‖_* = Σ σ_i(A)` and prove nonnegativity, triangle inequality, and unitary invariance under the required hypotheses. | Mathlib availability for rectangular SVD, singular values, and nuclear norm is **not assumed**. High risk. | Inventory first; restrict to diagonal or symmetric cases if needed. |
| L6 | SVT as a proximal map | If an SVD `A = UΣV^*` is available, `D_τ(A) = U diag(max(σ_i - τ, 0)) V^*` minimizes `½‖X - A‖_F² + τ‖X‖_*`. | Depends on L5 and a usable SVD/spectral theorem. High risk. | Conditional; diagonal-matrix version is the fallback. |
| L7 | Randomized SVD algebra | For `Q` with orthonormal columns, `A = QQ^*A + (I - QQ^*)A`, and the residual is the component outside the sketched subspace. Power-iteration identities follow from an SVD of `A`. | Deterministic linear algebra only. Probabilistic approximation bounds are out of scope. | In scope after L5/L6 inventory, or independently with an abstract SVD hypothesis. |
| L8 | Convergence statements | Toy scalar or quadratic proximal-gradient convergence under explicit strong-convexity/smoothness/step-size assumptions; monotone objective decrease where provable. | Full IALM convergence is out of scope. Even toy convergence needs careful assumptions. | Optional; only after L1–L4. |

### 2.3 Mathlib inventory is a gate, not an assumption

No theorem name, module path, or API shape is asserted in this document. Stage 0 must record:

- whether rectangular matrix SVD is available;
- whether singular values and nuclear norm are defined;
- whether matrix rank and finite support/cardinality APIs are sufficient;
- whether the available normed-space and matrix algebra APIs support the intended statements;
- which facts must be defined locally.

If the inventory is unfavorable, the track narrows rather than inventing an interface. Acceptable fallbacks include diagonal matrices, symmetric positive-semidefinite matrices, or an abstract hypothesis `A = UΣV^*` with the decomposition supplied as an assumption.

## 3. Exact mathematics versus floating-point implementation

Lean's `Real` and `Complex` types model exact mathematics. They do **not** model the rounding behavior of the Python/NumPy implementation.

Therefore:

- A theorem about `T_τ : ℝ → ℝ` does not imply that a `Float` implementation returns the correctly rounded result for every input.
- A proof of `W_v + W_a = 1` over an exact field does not prove that the floating-point mask arrays sum to exactly one; it proves the intended algebraic invariant.
- A proof of `A = QQ^*A + (I - QQ^*)A` does not prove the numerical stability of a QR or SVD routine.
- Lean 4's `Float` is executable, but it is not a verified IEEE-754 model for the purposes of this project. Do not derive floating-point guarantees from exact-real theorems.

The project will maintain a clear boundary:

1. **Formal spec:** exact definitions and theorems over `ℝ`, `ℂ`, or finite-dimensional real/complex vector spaces.
2. **Reference implementation:** Python/NumPy code with documented precision and tolerances.
3. **Empirical evidence:** numerical experiments, residual diagnostics, and audio metrics.

A future refinement proof could connect the formal spec to a floating-point implementation using a rounding model or interval arithmetic. That is not in the initial scope.

## 4. `sorry`, axiom, and trust audit

### 4.1 Policy

- Merged proofs must contain no `sorry` and no `admit`.
- New `axiom` declarations require explicit review and a documented justification. They are not a convenience for unfinished proofs.
- `unsafe`, `@[extern]`, `implemented_by`, and `native_decide` are treated as trust-relevant. They must be listed and reviewed; they are not silently accepted.
- `native_decide` may be useful for computation, but it is not a substitute for a proof of a general statement. Any use must be justified in the audit file.
- Standard Lean axioms such as `propext`, `Classical.choice`, and `Quot.sound` are expected in ordinary mathematics. The audit checks that no unexpected axiom, especially `sorryAx`, appears.

### 4.2 Audit commands and checks

The current local audit is `scripts/check_lean.sh`, run by `make lean`. It rejects `sorry`, `admit`, project-declared `axiom`, `unsafe`, `@[extern]`, `implemented_by`, and `native_decide` in project Lean sources; builds the default Lake targets; prints the axioms of the current public theorems; and fails on `sorryAx` or any axiom outside the explicit allowlist (`propext`, `Quot.sound`, `Classical.choice`). This is a local gate, not yet a CI workflow.

For each exported theorem, the audit file contains an axiom-printing command:

```lean
#print axioms MyProject.softThreshold_minimizer
```

Remaining CI hardening:

1. Generate `Audit.lean` automatically from an exported-theorem inventory so a
   new theorem cannot be omitted from the audit.
2. Keep the explicit axiom allowlist under review and fail on `sorryAx` or any
   unlisted axiom.
3. Strip comments/strings before the syntactic source scan or require manual
   review of every hit.
4. Fail on build warnings where the pinned toolchain supports warnings-as-errors;
   otherwise report warnings explicitly.
5. Cache the pinned Lean toolchain and, if adopted later, Mathlib.

The source scan is syntactic and can produce false positives in comments or strings. The CI script must strip comments or require manual review of every reported hit. A clean grep is not by itself a proof of soundness; the `#print axioms` check is the primary gate.

### 4.3 Project layout and CI shape

The existing `proofs/` directory contains:

- `lean-toolchain` with a pinned Lean version;
- `lakefile.toml` and `lake-manifest.json`;
- `VoiceSeparation/` modules for definitions and proofs;
- `VoiceSeparation/Audit.lean` for axiom printing;
- the repository-level `scripts/check_lean.sh` audit script.

A future CI workflow should restore the Mathlib cache before building, then run `make lean`. The CI job should be deterministic and network-free after dependency restoration. It should not block the empirical pipeline; a failing Lean job is reported separately from a failing audio experiment.

## 5. Staged plan

The plan is sized for one student working part-time alongside the empirical project. It is deliberately front-loaded with inventory and small proofs. If Stage 1 slips, Stages 2–4 are reduced rather than rushed.

| Stage | Timing | Work | Exit criterion | Fallback |
| --- | --- | --- | --- | --- |
| 0. Inventory and scaffold | Week 1 | Scaffold already exists (Lean pinned, integer scalar model, local audit). Complete the Mathlib inventory for SVD, singular values, nuclear norm, rank, support, and norm APIs; add CI. | A written inventory with links to actual declarations; `make lean` passes; CI reports the same result. | If Mathlib setup is impractical, keep the track as a documented proof design and do not claim formalization. |
| 1. Scalar and mask kernel | Weeks 2–3 | Extend the existing integer scalar lemmas to the real-valued L1 minimizer and matrix L2 complementarity. Add audit coverage for every new theorem. | Zero `sorry`; audit passes; statements match the numerical definitions. | Keep the integer model as the trusted core; defer real-valued or matrix generalizations if the API is awkward. |
| 2. Decomposition and projection | Weeks 4–6 | Prove L4 immediate invariants and L7 projection identity; decide whether L5/L6 are feasible. | At least L4 and L7 in a no-`sorry` build; documented decision on L5/L6. | Use diagonal matrices for L5/L6; keep the general case as a conjecture, not a theorem. |
| 3. SVT / nuclear norm (conditional) | Weeks 7–8 | If the inventory supports it, prove diagonal or symmetric SVT; otherwise formalize the abstract proximal statement under an SVD hypothesis. | A clearly scoped theorem with explicit assumptions; no hidden axioms. | Stop at the abstract statement; do not claim a general matrix SVD formalization. |
| 4. Toy convergence and integration | Weeks 9–10 | Optional L8 for a scalar/quadratic proximal method; connect formal definitions to the Python reference; write the theorem inventory. | A small convergence theorem under explicit assumptions, or a documented decision to omit it. | Omit convergence; deliver L1–L4 and the inventory. |
| 5. Hardening and write-up | Weeks 11–12 | CI cleanup, audit review, documentation, and a short report to the team. | Reproducible build and audit; all claims scoped; no `sorry`. | Freeze the verified subset and list open targets. |

### 5.1 Acceptance criteria

- The pinned toolchain builds from a clean checkout with the documented cache step.
- No `sorry` or `admit` in merged proofs.
- The axiom audit reports no `sorryAx` and no undocumented axioms.
- Every theorem has an explicit statement of assumptions and a documented relation to the numerical code.
- The documentation does not claim that floating-point behavior, audio quality, or IALM convergence has been verified.

## 6. Risks and non-goals

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Mathlib lacks a convenient rectangular SVD or nuclear-norm API | L5/L6 may be infeasible at the intended generality | Inventory first; restrict to diagonal/symmetric cases or an abstract SVD hypothesis |
| Mathlib API churn | Proofs break on upgrade | Pin versions; keep proofs small; isolate interface assumptions |
| Probabilistic randomized-SVD bounds are heavy to formalize | The strongest approximation guarantees are unavailable | Formalize deterministic identities and residuals; leave probability bounds as future work |
| Exact-real proofs do not transfer to `Float` | Risk of overclaiming numerical correctness | State the exact/floating-point boundary explicitly; keep numerical stability empirical |
| IALM convergence theory is substantial | A convergence proof could consume the whole project | Exclude global IALM convergence; allow only toy convergence with explicit assumptions |
| Schedule pressure | Partial formalization with `sorry` | Enforce the no-`sorry` merge policy; reduce scope instead |

**Non-goals:** PCP exact-recovery theorem, IALM global convergence, verified STFT/ISTFT or gammatone implementation, verified pitch tracking, verified audio quality, and verified floating-point error bounds.

## 7. Integration with the repository

- **Ownership:** A owns the Lean track and the audit configuration. A reviewer checks that theorem statements match the intended mathematics and that no claim outruns the proofs.
- **Inputs from the empirical team:** exact definitions of the mask, soft-threshold, and SVT used in code; index conventions; precision assumptions; representative edge cases.
- **Outputs to the empirical team:** a theorem inventory, explicit assumptions, and warnings about places where the implementation relies on unproved numerical properties.
- **Location:** the initial project is in `proofs/`; this document records its scope and the proposed expansion. CI should be added after the local audit is stable.
- **Reporting:** report proofs separately from audio results. A Lean build passing is not evidence of separation quality; an audio metric is not evidence of formal correctness.

## 8. References

- de Moura, L.; Ullrich, S. The Lean 4 Theorem Prover and Programming Language. CADE 28, LNCS 12699, 2021, pp. 625–635. DOI: [10.1007/978-3-030-79876-5_37](https://doi.org/10.1007/978-3-030-79876-5_37).
- The Mathlib Community. The Lean Mathematical Library. CPP 2020, pp. 367–381. DOI: [10.1145/3372885.3373824](https://doi.org/10.1145/3372885.3373824).
- Candès, E. J.; Li, X.; Ma, Y.; Wright, J. Robust Principal Component Analysis? *Journal of the ACM* **2011**, *58*(3), Article 11. DOI: [10.1145/1970392.1970395](https://doi.org/10.1145/1970392.1970395).
- Cai, J.-F.; Candès, E. J.; Shen, Z. A Singular Value Thresholding Algorithm for Matrix Completion. *SIAM Journal on Optimization* **2010**, *20*(4), 1956–1982. DOI: [10.1137/080738970](https://doi.org/10.1137/080738970).
- Halko, N.; Martinsson, P.-G.; Tropp, J. A. Finding Structure with Randomness: Probabilistic Algorithms for Constructing Approximate Matrix Decompositions. *SIAM Review* **2011**, *53*(2), 217–288. DOI: [10.1137/090771806](https://doi.org/10.1137/090771806).
