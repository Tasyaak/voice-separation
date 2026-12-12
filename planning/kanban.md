# Kanban board

> Generated from `planning/plan.csv` by `python scripts/render_plan.py`.
> Edit status/owner/dependencies in the CSV, then regenerate.

## Workflow

`Backlog → Ready → In Progress → Review → Done`; use `Blocked` with a note in the PR/issue.

## Backlog

| ID | Task | Owner | Milestone | Weeks | Depends on | Acceptance |
|---|---|---|---|---:|---|---|
| DATA-01 | Select datasets and create split manifest | L | M1 | 1–2 | SCOPE-01 | Dataset licenses, splits, checksums, and subset are documented |
| AUDIO-01 | Implement STFT/ISTFT and mixture invariants | L | M1 | 2–3 | SCOPE-01 | Round-trip and x=v+a tests pass on fixtures |
| EVAL-01 | Implement evaluation harness and metrics | L | M1 | 3–4 | AUDIO-01 | Metrics reproduce on deterministic synthetic fixtures |
| RPCA-02 | Validate classical full-SVD RPCA on synthetic data | O | M2 | 4–5 | RPCA-01 | Recovery accuracy, convergence, input-scale sensitivity, and representative failure cases are documented on a small reproducible synthetic suite |
| MASK-01 | Implement complementary soft masks and reconstruction | L | M2 | 4–5 | AUDIO-01 | Mixture consistency and mask edge cases are tested |
| PIPE-01 | Implement end-to-end separation pipeline and consistent RPCA input scaling | K | M2 | 5–6 | AUDIO-01;RPCA-01;MASK-01 | The baseline pipeline is tested end to end; normalization, inverse scaling, zero input, backend selection, and convergence status are handled consistently without changing the reference solver |
| WRPCA-01 | Implement weighted singular-value penalty | A | M3 | 5–6 | RPCA-01 | Weights, nonconvex caveat, and convergence are documented |
| GAM-01 | Prototype gammatone front-end and compare with STFT | L | M3 | 7–7 | AUDIO-01 | Front-end comparison is controlled and reproducible |
| HARM-01 | Prototype harmonic and VAD mask extensions | L | M3 | 8–8 | AUDIO-01 | Ablations isolate each extension and failure modes are logged |
| SVD-01 | Implement partial/truncated SVD backend for RPCA | O | M4 | 5–6 | RPCA-01 | Partial SVT is compared with full SVT; threshold coverage, approximation error, and any insufficient fixed-rank truncation are checked and reported |
| RSVD-01 | Implement randomized SVD with oversampling, power iterations, and residual checks | O | M4 | 6–8 | RPCA-01 | Configurable oversampling and power iterations are implemented; approximation error, orthogonality, residual checks, reproducibility, and runtime are evaluated against full SVD |
| ADAPT-01 | Implement adaptive randomized rank selection and full-SVD fallback | O | M4 | 8–9 | RSVD-01 | Rank decisions, threshold coverage, approximation diagnostics, and full-SVD fallback are tested and logged; uncertainty is not silently treated as exact SVT |
| STAB-01 | Evaluate numerical stability and convergence of RPCA variants | A | M5 | 9–9 | RPCA-02;ADAPT-01;PIPE-01 | Residuals, effective ranks, approximation errors, input-scale sensitivity, conditioning, and representative numerical failure cases are reported on a bounded suite |
| BENCH-01 | Run controlled quality/runtime/memory and convergence benchmarks | K | M5 | 9–10 | DATA-01;EVAL-01;PIPE-01;SVD-01;WRPCA-01;GAM-01;HARM-01;ADAPT-01;STAB-01;TUNE-01 | Final paired comparisons use common scaling, preprocessing, masks, hardware, and stopping policy unless explicitly varied; frozen validation settings, runtime, SVD time, iterations, memory, numerical accuracy, convergence status, and separation metrics are reported on held-out data |
| TUNE-01 | Run bounded RPCA parameter and ablation experiments | A | M5 | 8–9 | RPCA-02;PIPE-01;WRPCA-01;GAM-01;HARM-01 | A small predefined validation-only parameter and ablation study records accuracy, iteration count, runtime, and frozen settings; alternative penalty updates are optional and compared separately from SVD changes |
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
| RPCA-01 | Implement classical IALM with full SVD and SVT | O | M2 | 3–4 | SCOPE-01 | Primal/dual residuals and convergence are tested |

## Tracking rules

- Move a task to `In Progress` before starting work.
- Move to `Review` only after acceptance evidence is attached.
- Move to `Done` only when the definition of done in `team-plan.md` is met.
- Keep one owner per task; reassign by editing the CSV.
- For GitHub Projects, import `plan.csv` as a CSV issue import or mirror its fields.
