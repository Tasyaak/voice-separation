# Team roles and handoffs

Four-person project. Roles are responsibility bundles, not exclusive file
ownership. Reassign by editing the table below and `planning/plan.csv`, then
regenerating the Gantt/Kanban with `make plan`; announce the change in the
PR. `planning/team-plan.md` records the same role split for planning purposes.
If this file and `planning/team-plan.md` disagree, update both.

## Suggested roles

| ID | Role | Person | Core responsibility | Primary review duty |
| --- | --- | --- | --- | --- |
| R1 | Weighted RPCA, stability, and Lean verification | A | weighted objective and caveats, convergence diagnostics, conditioning/stability study, bounded parameter and convergence experiments, Lean 4 specification, proofs, and trust audit | Weighted-RPCA and Lean changes; numerical semantics proposed by R2 |
| R2 | Classical RPCA and SVD backends | O | IALM with full SVD/SVT, partial/truncated SVD, randomized SVD, power iterations, adaptive rank, residual checks, full-SVD fallback | Classical RPCA/SVD correctness, rank behavior, approximation diagnostics |
| R3 | Audio front-end and evaluation | L | STFT/ISTFT, masks, mixtures, dataset manifests, split hygiene, metrics, gammatone/harmonic/VAD extensions, listening checks | Audio I/O, dataset, metric, mask, and listening claims |
| R4 | Integration, benchmarking, and reporting | K | pipeline/CLI/config and consistent RPCA input scaling, controlled benchmark matrix, experiment registry, report, slides, Kanban/Gantt sync, delivery checks | Integration, benchmark fairness, reproducibility, report/slide consistency |

R1 and R2 must review each other's numerical changes at least once per
milestone. R3 and R4 pair on result tables so that numbers in the report and
slides come from the same generated artifact. Lean verification is a
first-class track, not a side quest: protect time for it in the plan and treat
its milestones like code milestones.

## Lean verification track

Primary owner: R1 (A). The track formalizes the mathematical model of the
implemented algorithms in Lean 4. The current package (`proofs/`) is a
small dependency-free exact-integer model; Mathlib may be added only with a
pinned revision, a build-time/licence justification, and an update to
`docs/lean-verification.md`. Formalization does not replace numerical testing
and does not claim that IEEE floating-point code is correct.

| Track responsibility | Primary | Required reviewer |
| --- | --- | --- |
| Lean project, toolchain, Mathlib pin (if used), build health | R1 | R4 for CI/reporting |
| Definitions and theorem statements for RPCA/SVT/soft threshold/masks | R1 | R2 for RPCA/SVD semantics; R3 for mask/audio model |
| Proofs and axiom/`sorry` audit | R1 | R2 (or R4 if R2 is unavailable) |
| Model-to-code mapping and trust boundary statement | R1 | R2 plus R4 |
| Reporting Lean results in report/slides | R4 | R1 |

Track rules:

- A theorem must state the assumptions (exact field, finite dimensions,
  nonnegativity, ordering) and name the model it is about. A theorem about an
  idealized real-valued model is not automatically a theorem about `Float`,
  BLAS, or the Python implementation.
- No `sorry`, `admit`, or custom `axiom` may enter `main`. The current audit
  (`scripts/check_lean.sh`) rejects all project-declared axioms. A temporary
  gap stays on a branch and is listed in the PR; permitting any exception
  requires changing the audit policy and `docs/lean-verification.md`, reviewed
  by R1 and R4, not just a PR note.
- Every merged Lean PR reports the output of `make lean` (or `./scripts/check_lean.sh`),
  including the `#print axioms` audit, and the exact `lake build` command.
- If the implementation uses floating point and no verified kernel is used,
  state plainly that proofs cover the exact-arithmetic model and numerical
  behavior is covered by tests/error analysis, not by the proof.
- Mathlib is pinned and treated as read-only if adopted. Do not patch
  `.lake/packages` or vendor Mathlib changes. The current `proofs/` package has
  no Mathlib dependency; adding one is a scoped decision, not an incidental
  import.
- Lean work items `LEAN-01` through `LEAN-05` in `planning/plan.csv` are the
  schedule of record (model/inventory, scalar and mask proofs, decomposition
  and residual invariants, audit, CI). Adjust dates in the CSV without dropping
  the audit.

## Ownership boundaries

These are defaults. The owner of a path is accountable for its correctness
and review, not the only person allowed to edit it.

| Path / area | Accountable | Required cross-review |
| --- | --- | --- |
| Weighted-RPCA, stability, and ablation modules under `src/voice_separation/`, `tests/` | R1 | R2 for classical RPCA/SVD interfaces; R3 for mask/audio contracts |
| Classical RPCA and full/partial/randomized/adaptive SVD modules under `src/voice_separation/`, `tests/` | R2 | R1 for weighted-RPCA/Lean semantics; R3 for audio interfaces |
| `proofs/`, `scripts/check_lean.sh`, `docs/lean-verification.md` | R1 | R2 for numerical semantics; R3 for mask/audio semantics; R4 for CI/reporting |
| `src/voice_separation/` audio/eval modules, `data/manifests/` | R3 | R2 for numerical interfaces; R1 for mask math; R4 for reporting contract |
| `benchmarks/`, controlled benchmark orchestration | R4 | R1 for stability; R2 for SVD backends; R3 for evaluation protocol |
| `src/voice_separation/` pipeline/CLI, `configs/`, `experiments/` | R4 | R1/R2 for numerical semantics; R3 for evaluation semantics |
| `report/`, `slides/`, `docs/`, `planning/` | R4 | R1/R2/R3 for their sections before submission |
| `.agents/` | R4 | R1/R2/R3 for their workflows |

Rules:

- A change that alters the weighted objective, stability diagnostics, or Lean
  model needs R1 sign-off.
- A change that alters classical RPCA, SVT, an SVD backend, rank selection, or
  stopping needs R2 sign-off.
- A change that alters a dataset split, audio representation, mask, metric
  implementation, or reported score needs R3 sign-off.
- A change that alters benchmark methodology, aggregation, or cross-method
  comparison needs R4 sign-off.
- A Lean theorem, definition, axiom, or trust-boundary change needs R1
  sign-off plus R2 (numerical semantics) or R3 (mask/audio semantics). Any
  `sorry`/custom-axiom exception also needs R4.
- A change that alters a reported table, figure, or reproducibility command
  needs R4 sign-off.
- The author never self-approves. If the accountable owner is the author,
  the cross-reviewer approves.

## Definition of ready (before starting)

- The task states the question, the expected artifact, and the validation
  command.
- Dependencies and data access are available, or the blocker is recorded.
- The task is small enough for one PR. Split numerical work from reporting.
- Any paper-specific assumption is listed as `[verify]`.

## Definition of done (project-wide)

A task is done only when all applicable items hold:

1. Code reviewed by the required reviewer; comments resolved.
2. Relevant tests/checks pass, and the command is in the PR description.
3. Configuration, seed, and environment are committed or recorded.
4. Raw result or log is stored/linked; no hand-entered numbers in the report.
5. Experiment log and Kanban status are updated; Gantt/milestone impact noted.
6. Report and slides sections that depend on the result are updated together.
7. New `[verify]` items are either resolved or explicitly assigned.
8. No generated build artifacts or credentials are committed.
9. For Lean changes: `make lean` (or `./scripts/check_lean.sh`) passes, the
   `sorry`/axiom audit is clean, and the model-to-code trust statement is
   updated.

Skill-specific definitions of done apply in addition to this list.

## Branch and PR conventions

Branch names use the task ID from `planning/plan.csv`:

```text
feat/<task-id>-<short-topic>     new capability
fix/<task-id>-<short-topic>      bug or numerical fix
exp/<task-id>-<short-topic>      experiment or benchmark
proof/<task-id>-<short-topic>    Lean specification, proofs, trust audit
docs/<task-id>-<short-topic>     report, slides, documentation
chore/<task-id>-<short-topic>    tooling or cleanup
```

Examples: `feat/RPCA-01-ialm-baseline`, `fix/MASK-01-istft-length`,
`exp/BENCH-01-controlled-matrix`, `proof/LEAN-02-scalar-invariants`,
`docs/REPORT-01-methods-section`. If a task is not in the CSV yet, add it
first or use a clearly named `chore/` branch and link the issue.

PR rules:

- Target `main`; keep `main` reviewable and green.
- One logical change per PR. Do not mix a numerical change with a report
  rewrite.
- PR description includes: scope, what is intentionally out of scope,
  verification command(s), result artifact path, `[verify]` items, and
  reviewer focus.
- Do not commit generated PDFs, caches, datasets, or large audio unless the
  delivery policy explicitly requires it.
- Rebase or merge from `main` before requesting review; never force-push a
  branch someone else is reviewing without notice.
- Link the Kanban card and experiment ID in the PR.

Handoff template (paste into the PR or card):

```text
Handoff: R<from> -> R<to>
Task: <planning/plan.csv ID>
Artifact: <branch/commit, files, experiment ID>
Reproduce: <exact command>
Checks run: <commands + pass/fail>
Known gaps / [verify]: <list>
Review focus: <one or two concrete questions>
Deadline: <date>
```

## Four-person handoff protocol

- Producer hands off only when the artifact is runnable and the reproduction
  command has been executed at least once. "It should work" is not a handoff.
- Reviewer responds within one working day with either approval, blocking
  comments, or a request to split the PR.
- Numerical handoff (R1 <-> R2): include the matrix shapes, objective,
  rank/threshold, residual or accuracy metric, and the reference used.
- Lean handoff (R1 -> R2/R3/R4): include theorem names, exact assumptions,
  the model-to-code mapping, the `lake build` command, `#print axioms`
  output, and any `[verify]` trust-boundary item. Reviewers check the theorem
  statement, not only that it compiles.
- Audio/evaluation handoff (R3 -> R4): include the dataset version, split
  manifest, representation/mask settings, metric configuration, aggregate
  statistic, and per-track artifact.
- SVD/backend handoff (R2 -> R1/R4): include backend parameters, effective
  rank, approximation residual, fallback behavior, and benchmark environment.
- Integration handoff (R4 -> everyone): include the report table/figure path,
  the generating script, and the exact command that regenerates it.
- If ownership changes mid-task, update the table and transfer the open PR to
  the new owner; do not leave two people editing the same files.

## Kanban and cadence

`planning/plan.csv` is the task source of truth. Regenerate `planning/gantt.md`
and `planning/kanban.md` with `make plan` (`python scripts/render_plan.py`);
do not hand-edit the generated views. Columns: `Backlog -> Ready -> In
progress -> Review -> Blocked -> Done`. Limit work in progress to one primary
task per person. A weekly 30-minute sync covers blockers, boundary changes,
and the next milestone. Record decisions in the experiment log or PR, not only
in chat. See `planning/team-plan.md` for the agreed cadence.

## Definition of done links

Task acceptance criteria live in `planning/plan.csv`. The project-wide
checklist above is additional; if they conflict, the stricter requirement
applies and the CSV acceptance text is updated through `make plan`.
