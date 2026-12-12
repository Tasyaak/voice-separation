# Team plan

The initials come from the existing repository README. Reassign owners by editing
`planning/plan.csv`; the Gantt and Kanban views are regenerated from that file.

## Roles

| Person | Primary role | Owns | Must review |
|---|---|---|---|
| A | Weighted RPCA, stability, and formal verification | weighted objective, convergence diagnostics, conditioning/stability study, bounded parameter and convergence experiments, Lean 4 proofs and proof audit | Classical RPCA/SVD changes by O; proof statements by K |
| O | Classical RPCA and SVD backends | IALM with full SVD/SVT, partial/truncated SVD, randomized SVD, power iterations, adaptive rank, full-SVD fallback | Weighted-RPCA and Lean semantics by A; audio contracts by L |
| L | Audio front-end and evaluation | datasets, STFT/ISTFT, masks, metrics, gammatone front end, harmonic/VAD masks, listening checks | Numerical interfaces by O; result reporting by K |
| K | Integration, benchmarking, reproducibility, delivery | pipeline and consistent RPCA input scaling, controlled benchmark matrix, experiment manifests, report, slides, planning, CI coordination | Every milestone release; inputs from A, O, and L |

Roles are not silos. A and O review each other's numerical changes, L reviews
audio/evaluation contracts, and K coordinates cross-cutting benchmarks and
integration. K should not become the only person who understands integration.

## Working agreement

1. One task = one owner and one acceptance criterion in `planning/plan.csv`.
2. Keep changes small; open a pull request or ask for review before merging.
3. Record every experiment in a manifest: commit, config, dataset subset, seed,
   command, runtime, hardware, and output path.
4. Never compare methods with different preprocessing, masks, stopping rules, or
   hardware unless the difference is the declared experimental variable.
5. Report failed runs and numerical failures; do not silently discard them.
6. Keep Lean claims precise: a theorem about an exact model does not automatically prove the
   floating-point Python implementation correct. Record the model, assumptions, axioms, and
   any `sorry` declarations.
7. Update task status when work starts and immediately when it finishes.
8. Preserve the classical full-SVD reference policy; use the same recorded
   input scaling across compared backends. Evaluate changes to IALM parameters
   or penalty updates separately from SVD acceleration.
9. Begin baseline integration and development benchmarks as soon as their inputs
   are runnable. Final benchmarks require the declared methods and frozen
   validation settings; record failed or missing runs explicitly.

## Suggested cadence

- **Weekly planning:** 30 minutes; K facilitates, owners update statuses.
- **Technical checkpoint:** 45 minutes; demonstrate runnable output, not slides.
- **Milestone review:** all four people; verify acceptance criteria and decide
  whether the next milestone is unblocked.

## Branches and handoffs

- Branch: `feat/<task-id>-short-name`, for example `feat/RPCA-01-ialm-baseline`.
- Commit messages should include the task ID when practical.
- A handoff must state: what changed, how to run it, tests/evidence, known risks,
  and the next task ID.
- Integration branch: `main`; require one review for code and two reviews for
  changes that affect reported results.

## Definition of done

A task is done only when:

- acceptance criteria in `planning/plan.csv` are satisfied;
- code/config is committed and another team member can reproduce the result;
- tests or a documented numerical validation pass;
- Lean tasks additionally require `lake build`, a `sorry`/axiom audit, and a note mapping
  each theorem to the exact model it verifies;
- limitations and failed cases are recorded;
- report/slide implications are noted in the task or experiment log.
