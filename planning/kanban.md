# Kanban board

> Generated from `planning/plan.csv` by `python scripts/render_plan.py`.
> Edit status/owner/dependencies in the CSV, then regenerate.

## Workflow

`Backlog → Ready → In Progress → Review → Done`; use `Blocked` with a note in the PR/issue.

## Backlog

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| DATA-01 | Select datasets and create split manifest | L | M1 | 1–2 | SCOPE-01 | Dataset licenses, splits, checksums, and subset are documented |
| AUDIO-01 | Implement STFT/ISTFT and mixture invariants | L | M1 | 2–3 | DATA-01 | Round-trip and x=v+a tests pass on fixtures |
| EVAL-01 | Implement evaluation harness and metrics | L | M1 | 3–4 | AUDIO-01 | Metrics reproduce on deterministic synthetic fixtures |
| RPCA-02 | Validate classical full-SVD RPCA on synthetic data | O | M2 | 4–5 | RPCA-01 | Recovery and failure cases are documented |
| MASK-01 | Implement complementary soft masks and reconstruction | L | M2 | 4–5 | RPCA-01 | Mixture consistency and mask edge cases are tested |
| WRPCA-01 | Implement weighted singular-value penalty | A | M3 | 5–6 | RPCA-02 | Weights, nonconvex caveat, and convergence are documented |
| GAM-01 | Prototype gammatone front-end and compare with STFT | L | M3 | 7–7 | WRPCA-01 | Front-end comparison is controlled and reproducible |
| HARM-01 | Prototype harmonic and VAD mask extensions | L | M3 | 8–8 | WRPCA-01 | Ablations isolate each extension and failure modes are logged |
| SVD-01 | Implement partial/truncated SVD backend | O | M4 | 5–6 | RPCA-01 | Backend matches full SVT on test matrices |
| RSVD-01 | Implement randomized SVD with oversampling, power iterations, and residual checks | O | M4 | 6–8 | RPCA-01 | Configurable oversampling and power iterations are implemented; approximation error, orthogonality, residual checks, reproducibility, and runtime are evaluated against full SVD |
| ADAPT-01 | Implement adaptive rank and full-SVD fallback | O | M4 | 8–9 | RSVD-01 | Rank decisions are logged and never silently truncate |
| STAB-01 | Run conditioning and numerical-stability study | A | M5 | 9–9 | RPCA-02;ADAPT-01 | Residual, rank, tolerance, and conditioning results are reported |
| BENCH-01 | Run controlled quality/runtime/memory benchmark matrix | K | M5 | 9–10 | EVAL-01;WRPCA-01;GAM-01;HARM-01;ADAPT-01;STAB-01 | Same preprocessing, masks, hardware, and stopping policy are enforced |
| TUNE-01 | Run predeclared parameter and ablation experiments | A | M5 | 10–10 | BENCH-01 | Search space and selected settings are documented without test leakage |
| LEAN-01 | Define exact Lean model and theorem inventory | A | M3 | 4–4 | SCOPE-01 | Definitions mirror implemented scalar/operator semantics and assumptions are explicit |
| LEAN-02 | Prove scalar threshold and mask invariants | A | M3 | 5–6 | LEAN-01 | Theorems compile without sorry and are linked to implementation tests |
| LEAN-03 | Prove decomposition and residual invariants | A | M4 | 7–8 | LEAN-02;RPCA-02 | Exact-arithmetic statements compile and floating-point limits are documented |
| LEAN-04 | Audit axioms sorry declarations and trusted code | A | M5 | 9–10 | LEAN-03 | Automated audit fails on forbidden sorry or unexpected axioms |
| LEAN-05 | Integrate Lean checks into CI and reproduction docs | A | M6 | 11–11 | LEAN-04 | lake build and audit pass from a clean checkout |
| REPORT-01 | Draft methods and experimental setup in report | K | M6 | 10–10 | RPCA-02;BENCH-01 | Claims map to experiment manifests and citations |
| SLIDES-01 | Draft results-oriented presentation | K | M6 | 10–11 | REPORT-01 | Slides contain verified results and clear limitations |
| REPRO-01 | Create clean reproduction command and audit | K | M6 | 11–11 | BENCH-01;REPORT-01 | Fresh checkout reproduces headline table or documents blockers |
| REVIEW-01 | Cross-review code report slides Lean proofs and results | K | M6 | 11–11 | SLIDES-01;REPRO-01;LEAN-05 | Every team member signs off; open issues are triaged |
| FINAL-01 | Finalize report slides and repository release | K | M6 | 12–12 | REVIEW-01 | Report and slides compile; final commit is tagged |

## Ready

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| — | No tasks | — | — | — | — | — |

## In Progress

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| — | No tasks | — | — | — | — | — |

## Review

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| — | No tasks | — | — | — | — | — |

## Blocked

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| — | No tasks | — | — | — | — | — |

## Done

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| SCOPE-01 | Freeze research questions and success criteria | K | M0 | 1–1 | — | Research questions and metrics are documented and reviewed |
| RPCA-01 | Implement classical IALM with full SVD and SVT | O | M2 | 3–4 | AUDIO-01 | Primal/dual residuals and convergence are tested |

## Tracking rules

- Move a task to `In Progress` before starting work.
- Move to `Review` only after acceptance evidence is attached.
- Move to `Done` only when the definition of done in `team-plan.md` is met.
- Keep one owner per task; reassign by editing the CSV.
- For GitHub Projects, import `plan.csv` as a CSV issue import or mirror its fields.
