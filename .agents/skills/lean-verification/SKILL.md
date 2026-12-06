---
name: lean-verification
description: "Use when setting up Lean 4/Mathlib for this project, writing theorem statements about RPCA/SVT/masks, reviewing proofs, managing axioms or sorry, or adding Lean CI. Covers faithful modelling of implemented algorithms, proof/executable separation, Mathlib policy, trust audits, and floating-point limitations."
---

# Lean verification for the RPCA/SVS project

Lean verification is a first-class track owned primarily by A (R1). Its job is
to make exact mathematical claims about the algorithms precise and
machine-checked. It is not a substitute for numerical testing and it does not
prove the Python/NumPy implementation correct unless a refinement or verified
kernel explicitly connects the two.

The current project lives in `proofs/` and uses a pinned Lean 4 toolchain with
no Mathlib dependency. `docs/lean-verification.md` is the policy of record;
`proofs/README.md` records the current trust boundary and the audit command.
Mathlib may be adopted later only with a pinned revision and a documented
build-time/licence justification.

Reference paper: DOI 10.3390/s23063015. `[verify]` every paper-specific
algorithm detail before stating it as a definition or theorem.

## Trigger conditions

- Creating or changing the Lean 4 package, toolchain, Mathlib pin, or audit
  script.
- Stating a theorem about RPCA, IALM, SVT, soft thresholding, masks, rank, or
  reconstruction.
- Reviewing a Lean proof, a `sorry`, or an `axiom`.
- Adding Lean to CI or preparing the trust-boundary section of the report.
- Claiming that a proof covers the shipped implementation.

Not for: proving IEEE floating-point properties of NumPy/BLAS (unless a
verified kernel is the explicit deliverable), or replacing the numerical
tests in `rpca-svs` and `numerical-svd`.

## Setup workflow

The package already exists in `proofs/`; use it rather than creating a second
Lean project. The toolchain is pinned in `proofs/lean-toolchain`, and the build
is driven by `proofs/lakefile.toml`.

0. Install `elan` if needed (`proofs/README.md` has OS-specific notes), then
   install the pinned toolchain:

   ```bash
   elan toolchain install
   lake --version
   ```

1. Use Lean 4 through `elan`; keep `proofs/lean-toolchain` and
   `proofs/lake-manifest.json` committed. The toolchain must match the pinned
   Mathlib revision if Mathlib is used.
2. Add Mathlib only as a reviewed dependency, at a pinned revision, using the
   current Mathlib installation instructions. Do not hand-edit generated
   dependency files. Record why the dependency is needed.
3. Fetch the Mathlib cache only if Mathlib is present, then build:

   ```bash
   cd proofs
   lake exe cache get   # only when Mathlib is a dependency
   lake build
   lake env lean VoiceSeparation/Audit.lean
   ```

   From the repository root, prefer `make lean` or
   `./scripts/check_lean.sh`.

4. Enable strictness where practical:

   ```lean
   set_option autoImplicit false
   ```

   Avoid accidental implicit variables in theorem statements.

5. Keep the dependency tree minimal: import specific Mathlib modules rather
   than `import Mathlib` when build time matters. The current dependency-free
   package should stay dependency-free unless a theorem needs more.

6. Pin versions in CI and never run `lake update` in CI. Cache `.lake` keyed by
   the toolchain and manifest. Do not commit `.lake/`.

`[verify]` exact Lake/Mathlib commands against the installed versions; the
commands above are the normal shape, not a guarantee for every Lean release.

## Verification workflow

1. Write or update the exact definition in `Spec/`, with dimensions, field,
   and assumptions explicit.
2. State the theorem and its model-to-code relation in the trust table
   (`proofs/README.md` or `proofs/TRUST.md`) before proving it. If the relation
   is missing, stop and clarify the claim.
3. Prove small lemmas first; use Mathlib where it matches, local proofs where
   it does not.
4. Run `lake build`, then the `sorry`/`admit` guard, then the `#print axioms`
   audit. Fix or explicitly escalate every finding.
5. Update the theorem inventory and the report/slides claim. State the exact
   model covered and the floating-point boundary.
6. Hand off to the required reviewer with the theorem names, assumptions,
   build command, and audit output.

## Repository layout for proofs

```text
proofs/
├── lakefile.toml
├── lean-toolchain
├── lake-manifest.json
├── VoiceSeparation.lean
├── VoiceSeparation/
│   ├── Scalar.lean    current exact integer model
│   ├── Spec/          exact mathematical definitions and statements
│   ├── Model/         pure executable model, if needed for refinement
│   ├── Proofs/        theorem proofs
│   └── Audit.lean     #print axioms and inventory checks
├── TRUST.md           optional trust boundary table (or use README.md)
└── README.md          trust boundary, build command, theorem inventory

docs/lean-verification.md   project policy of record
scripts/check_lean.sh       sorry/axiom audit and build driver
```

Adjust paths to the agreed structure; do not create a parallel `lean/` tree.
Proof code is kept separate from production Python/NumPy code. If a verified
kernel is extracted or linked into production, document the extraction/FFI
boundary and who reviewed it.

## Faithful modelling of implemented algorithms

A theorem is useful only if its statement is about the algorithm the project
actually runs, or if a clear refinement relation connects them.

Required model-to-code table in `proofs/README.md` (or `proofs/TRUST.md`):

| Lean definition/theorem | Implementation | Relation | Status |
| --- | --- | --- | --- |
| `softThreshold` | `rpca.soft_threshold` | same formula; exact `ℝ`/`ℚ` vs `Float` | `[verify]` |
| `svt` | `rpca.svt` | spec over exact matrices; backend approximate | `[verify]` |
| `maskPartition` | `audio.masks` | exact partition identity; float rounding separate | `[verify]` |
| IALM update | `rpca.ialm` | one-step refinement, not convergence | `[verify]` |

Rules:

- Keep the trusted definition base small. Every definition is part of the
  trusted boundary: use short, readable definitions that mirror the
  implementation, review changes like theorem statements, and avoid `opaque`,
  `unsafe`, `@[extern]`, or `implemented_by` unless explicitly reviewed and
  listed in the trust table.
- Write definitions at the same level of abstraction as the algorithm:
  dimensions, matrix orientation, nonnegativity, weighting, and update order
  must be explicit.
- Do not prove a theorem about a simplified recurrence while presenting it as
  a theorem about the shipped loop. Either prove the refinement obligation or
  label the result as a model theorem.
- If the implementation uses a different definition (e.g. clipping negatives,
  different `lambda`, a different mask power), record the gap. A proof about
  the unclipped model does not cover the clipped implementation.
- Prove small, composable facts first: scalar thresholding, singular-value
  shrinkage on diagonal matrices, mask sums, finite-sum linearity. Avoid
  stating a deep IALM convergence theorem unless the project is prepared to
  prove or cite it properly.
- Convergence guarantees for IALM/reweighted RPCA are delicate. A machine-
  checked one-step identity is valuable; an unproved "converges" theorem with
  hidden assumptions is not.
- Use `ℚ` when exact executable arithmetic matters and `ℝ` when analysis or
  ordering matters. State which and why. Rational models avoid rounding but
  can have different cost and denominator growth.

Schematic definition matching the current exact-integer model (the current
file uses `Int` and `omega`; matrix extensions may use `ℚ` or `ℝ`):

```lean
namespace VoiceSeparation

/-- Scalar soft threshold, matching the implementation formula. -/
def softThreshold (tau x : Int) : Int :=
  if 0 ≤ x then max (x - tau) 0 else -max (-x - tau) 0

/-- Target theorem to prove in `Proofs/`: for `tau >= 0`, the scalar soft
    threshold is zero iff `x` is within the threshold.
    State it with the exact `Int` absolute-value API; do not declare it as an
    axiom and do not commit a placeholder proof. -/

end VoiceSeparation
```

A real proof obligation must be discharged in `Proofs/` and audited. The skill
deliberately does not include a placeholder `sorry` that could be copied into
the repository.

## Proof versus executable code

- Keep specifications (`Prop`/`def` over exact structures), executable models
  (pure functions over `List`/`Fin`/`Matrix`), and proofs in separate modules.
- Proofs may use classical logic and Mathlib if adopted; production numerical
  code should not depend on Mathlib or Lean at runtime unless a verified kernel
  is an explicit deliverable.
- If Lean computes a result via `#eval`, that is testing, not a theorem.
- If a verified kernel is extracted and called from Python, the extraction/FFI
  layer is trusted code: document its assumptions, review it, and test the
  boundary.
- A theorem about an exact real matrix does not imply that a `Float32` matrix
  with BLAS reductions produces the same singular vectors. State the covered
  model in the theorem name or docstring when ambiguity is possible.

## Mathlib policy

- The current `proofs/` package has no Mathlib dependency. Keep it that way
  unless a missing lemma justifies the build-time, cache, and licence cost.
- If adopted, pin a Mathlib revision compatible with `proofs/lean-toolchain`;
  commit the manifest and record the decision in `docs/lean-verification.md`.
- Treat Mathlib as read-only. Never patch `.lake/packages/mathlib` or vendor
  local Mathlib changes into the project.
- Prefer existing Mathlib lemmas and conventions. If a lemma is missing, prove
  it locally in `Proofs/`, with a comment and an upstream issue/PR if useful.
- Do not import all of Mathlib into small files without a build-time reason.
- Mathlib's standard axioms are acceptable in the trust report. Typical
  `#print axioms` output includes `propext`, `Classical.choice`, and
  `Quot.sound`; these are not the same as a hidden `sorryAx`.
- `native_decide` (and compiler-evaluation shortcuts) introduces additional
  trust in the compiler. Treat it as an extra trust assumption and require
  explicit review; do not use it to hide an unproved mathematical step.
- Check the license and citation expectations for Mathlib and any borrowed
  formalization before publishing.

## `sorry`, `axiom`, and trust audit

Blocking policy:

- No `sorry`, `admit`, or custom `axiom` on `main`.
- The current audit (`scripts/check_lean.sh`) rejects every project-declared
  `axiom`; it is not an allowlist for exceptions. The policy of record is
  `docs/lean-verification.md`.
- Temporary gaps stay on a branch and are named in the PR.
- Any policy exception requires an update to the audit script and
  `docs/lean-verification.md`, naming the theorem, assumption, why it is
  acceptable, the reviewer, and the removal plan. R1 and R4 must approve.
- A theorem whose proof depends on `sorry` has `sorryAx` in its axiom printout.
  That is a failure, not a warning.

Audit commands (run from the repository root unless noted):

```bash
# Full local gate: build, source guard, and #print axioms audit.
make lean
# Equivalent: ./scripts/check_lean.sh

# Or from proofs/:
cd proofs
lake build
lake env lean VoiceSeparation/Audit.lean

# Source-level guard used by the script; excludes dependencies.
grep -RIn --include='*.lean' -E '\b(sorry|admit)\b' VoiceSeparation
```

Example `VoiceSeparation/Audit.lean` contents (extend the list as theorems are
added):

```lean
import VoiceSeparation.Scalar

#print axioms VoiceSeparation.softThreshold_zero
#print axioms VoiceSeparation.residual_eq_zero_iff
#print axioms VoiceSeparation.weights_sum_to_one
#print axioms VoiceSeparation.estimates_sum_to_mixture
```

CI must fail on:

- non-zero `lake build` status;
- any `sorryAx` in the audit output;
- any custom axiom not permitted by the current policy;
- a source-level `sorry`/`admit` hit (after excluding `.lake`);
- a theorem inventory entry with no corresponding audit line, if the project
  automates that check.

The current `scripts/check_lean.sh` builds, rejects unfinished and
trust-extending source declarations, prints the axiom list, and fails on
`sorryAx` or an axiom outside the explicit allowlist. The source grep is a
conservative guard and can produce false positives in comments or strings; the
compiled `#print axioms` audit is authoritative for the listed theorems. Keep
the theorem list complete and automate its generation when CI is added.

## Floating-point limitations

This is the most important warning in this skill.

- Lean's `Float` is not a verified IEEE 754 implementation by default. It is
  not a field, and real-analysis tactics do not apply to it.
- A theorem over `ℝ` or `ℚ` does not automatically imply anything about
  `Float32`/`Float64`, NumPy, BLAS, or GPU reductions. Rounding,
  non-associativity, overflow, underflow, NaN/Inf, FMA contraction, and
  nondeterministic reduction order all sit outside the exact model.
- Do not write "formally verified" for the production implementation when the
  proof covers only an exact-arithmetic abstraction.
- Acceptable paths to an implementation claim:
  1. verify an exact kernel and extract/link it, with a refinement proof and a
     reviewed FFI boundary;
  2. formalize IEEE semantics and prove error bounds for the actual operation
     sequence, including assumptions about rounding and reductions;
  3. otherwise state that proofs cover the mathematical specification and
     that numerical correctness is supported by tests, not proof.
- Numerical error analysis and tests remain mandatory. Link the Lean theorem
  to the corresponding `rpca-svs`/`numerical-svd` tests in the trust table
  (`proofs/README.md` or `proofs/TRUST.md`).
- Avoid proving statements that are false in floating point (e.g. exact
  associativity or exact mask partition after rounding) and presenting them as
  runtime guarantees.

## Suggested theorem inventory

Start small and grow only with review:

1. Scalar soft threshold: zero iff `|x| <= τ` (for `τ >= 0`); proximal-optimality
   statement for `τ|x| + 1/2 (y-x)^2` if the library supports it.
2. SVT on diagonal matrices: each diagonal entry is `max(σ - τ, 0)`; rank is
   the count above `τ`.
3. SVT monotonicity/shrinkage: singular values do not increase; values below
   `τ` vanish. `[verify]` the available Mathlib spectral/SVD API before
   committing to a general matrix statement.
4. Mask partition: if `mv i + ma i = 1` for every bin and both use the same
   phase, the reconstructed complex spectra sum to the mixture spectrum.
5. One-step IALM identities: the residual update equals `M - L - S`; the
   threshold arguments match the implementation.
6. Weighted soft threshold: for nonnegative weights, the zero condition is
   `|x| <= τ w`; uniform weights reduce to the unweighted scalar case.

Do not state a general SVD/nuclear-norm theorem until the required Mathlib
API is confirmed available. `[verify]` availability and version.

## CI checks

Add a dedicated Lean job (CI integration is owned by R4, content by R1):

- restore `~/.elan` and `proofs/.lake` caches keyed by
  `proofs/lean-toolchain` and `proofs/lake-manifest.json`;
- run `make lean` or `./scripts/check_lean.sh`;
- run the source `sorry`/`admit` guard;
- run `VoiceSeparation/Audit.lean` and fail on `sorryAx` or an axiom outside
  the current allowlist;
- verify the trust table lists every exported theorem and its code mapping.

Keep the job required for merge, but separate from fast numerical unit tests so
Lean build time does not block routine work. Record the Lean/Mathlib versions
in the report and artifact metadata.

## Outputs

- A buildable Lean package with pinned toolchain and Mathlib revision (if
  Mathlib is adopted).
- Exact definitions matching the implemented algorithms, with explicit
  assumptions and matrix orientation.
- Theorems with proofs, plus a theorem inventory and model-to-code table.
- A trust table listing allowed axioms, `sorry` exceptions (ideally none), and
  the floating-point boundary (`proofs/README.md` or `proofs/TRUST.md`).
- Axiom audit output and a CI job that enforces the policy.
- A short report/slides section stating exactly what is and is not proved.

## Definition of done

- `lake build` succeeds on a clean checkout with the pinned toolchain.
- No `sorry`, `admit`, or unapproved custom `axiom` remains.
- `#print axioms` for every exported theorem shows only allowed axioms.
- Every theorem in the inventory names its assumptions and maps to an
  implementation or an explicitly labelled model.
- The floating-point claim is scoped honestly: exact-model theorem, verified
  kernel, or no implementation-correctness claim.
- The trust table and the report section agree; R1 plus the required reviewer
  approved the statements.
- CI enforces the build and audit; the job is required before merge.
