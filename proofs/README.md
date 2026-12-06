# Lean verification

This directory is a small Lean 4 project for **exact-arithmetic** statements
about the separation model. It is primarily owned by team member A, but theorem
statements and audit results must be reviewed by the whole team.

> A proof about an integer/rational/real model does not automatically prove that
> Python/NumPy floating-point code is correct. The report must state exactly
> which model each theorem covers and which implementation gap remains.

## Current verified foundation

`VoiceSeparation/Scalar.lean` proves:

- zero-threshold scalar soft thresholding is the identity;
- a scalar RPCA residual is zero iff `m = l + s`;
- complementary scalar weights sum to one;
- complementary scalar masks preserve the mixture exactly.

These are deliberately small, dependency-free theorems. They are a foundation,
not a claim that the full SVD/RPCA implementation has been verified.

## Setup

The repository pins Lean in `lean-toolchain` and uses Lake.

### Install with elan (Linux/macOS)

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
elan toolchain install
```

### Install with Nix

```bash
nix shell nixpkgs#elan -c elan toolchain install
```

On Windows, install `elan` from its GitHub releases or use `nix`/WSL, then run
`elan toolchain install` from this directory.

## Build and audit

From the repository root:

```bash
make lean
# equivalent:
./scripts/check_lean.sh
```

From `proofs/`:

```bash
lake build
lake env lean VoiceSeparation/Audit.lean
```

The audit script:

1. rejects `sorry`, `admit`, project-declared `axiom`, `unsafe`, `@[extern]`,
   `implemented_by`, and `native_decide` in project Lean sources;
2. builds all default targets;
3. prints the axioms used by the current public theorems;
4. fails on `sorryAx` or any axiom outside the explicit allowlist.

The current allowlist is `propext`, `Quot.sound`, and `Classical.choice`.
Changing it requires a reviewed update to `docs/lean-verification.md`.

## Proof roadmap

1. Keep scalar definitions aligned with `voice_separation` operators.
2. Add exact matrix/vector models and decomposition invariants.
3. Check Mathlib availability before depending on it; do not assume a theorem
   exists because its name sounds plausible.
4. Prove properties under explicit assumptions (nonnegative thresholds, mask
   bounds, exact decompositions, convergence hypotheses).
5. Connect theorem statements to executable tests with property-based or
   deterministic boundary cases.
6. Add CI only after the local build is reproducible.

## Trusted boundary

The trusted boundary currently consists of Lean core, the definitions in
`VoiceSeparation/Scalar.lean`, and the interpretation linking those definitions
to the Python algorithm. The latter is a human-reviewed correspondence, not a
machine-checked refinement proof.

## Planned higher-level proof candidates

- soft-threshold sign, shrinkage, and fixed-point properties;
- complementary-mask bounds and mixture consistency;
- residual/update invariants for one IALM step;
- exact SVT/nuclear-norm facts, only after checking Mathlib support;
- convergence statements under explicit hypotheses, avoiding unjustified
  claims for nonconvex weighted RPCA;
- randomized-range residual bounds under clearly stated assumptions.

Do not add a theorem merely to increase the count. Prefer a small theorem with a
clear executable correspondence and no `sorry`.
