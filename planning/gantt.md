# Gantt chart

> Generated from `planning/plan.csv` by `python scripts/render_plan.py`.
> Edit the CSV, not this file. Weeks are relative project weeks.

```mermaid
gantt
    title Singing Voice Separation — 12-week plan
    dateFormat  X
    axisFormat  Week %s
    excludes weekdays
    section M0
    SCOPE-01 Freeze research questions and success criteria :done, 1, 1w
    section M1
    DATA-01 Select datasets and create split manifest :backlog, 1, 2w
    AUDIO-01 Implement STFT/ISTFT and mixture invariants :backlog, 2, 2w
    EVAL-01 Implement evaluation harness and metrics :backlog, 3, 2w
    section M2
    RPCA-01 Implement classical IALM with full SVD and SVT :done, 3, 2w
    RPCA-02 Validate classical full-SVD RPCA on synthetic data :backlog, 4, 2w
    MASK-01 Implement complementary soft masks and reconstruction :backlog, 4, 2w
    PIPE-01 Implement end-to-end separation pipeline and consistent RPCA input scaling :backlog, 5, 2w
    section M3
    WRPCA-01 Implement weighted singular-value penalty :backlog, 5, 2w
    GAM-01 Prototype gammatone front-end and compare with STFT :backlog, 7, 1w
    HARM-01 Prototype harmonic and VAD mask extensions :backlog, 8, 1w
    LEAN-01 Define exact Lean model and theorem inventory :backlog, 4, 1w
    LEAN-02 Prove scalar threshold and mask invariants :backlog, 5, 2w
    section M4
    SVD-01 Implement partial/truncated SVD backend for RPCA :backlog, 5, 2w
    RSVD-01 Implement randomized SVD with oversampling, power iterations, and residual checks :backlog, 6, 3w
    ADAPT-01 Implement adaptive randomized rank selection and full-SVD fallback :backlog, 8, 2w
    LEAN-03 Prove decomposition and residual invariants :backlog, 7, 2w
    section M5
    STAB-01 Evaluate numerical stability and convergence of RPCA variants :backlog, 9, 1w
    BENCH-01 Run controlled quality/runtime/memory and convergence benchmarks :backlog, 9, 2w
    TUNE-01 Run bounded RPCA parameter and ablation experiments :backlog, 8, 2w
    LEAN-04 Audit axioms sorry declarations and trusted code :backlog, 9, 2w
    section M6
    LEAN-05 Integrate Lean checks into CI and reproduction docs :backlog, 11, 1w
    REPORT-01 Draft methods and experimental setup in report :backlog, 10, 1w
    SLIDES-01 Draft results-oriented presentation :backlog, 10, 2w
    REPRO-01 Create clean reproduction command and audit :backlog, 11, 1w
    REVIEW-01 Cross-review code report slides Lean proofs and results :backlog, 11, 1w
    FINAL-01 Finalize report slides and repository release :backlog, 12, 1w
```

Coverage: weeks 1–12. See `team-plan.md` for roles and cadence.
