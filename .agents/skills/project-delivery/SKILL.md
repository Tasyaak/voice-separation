---
name: project-delivery
description: "Use when coordinating the report, slides, experiment log, Kanban, Gantt, and four-person handoffs; when deciding whether work is done; or when keeping results and narrative synchronized across artifacts."
---

# Project delivery and synchronization

Load this skill for integration, planning, and delivery work. Role ownership,
review rules, and branch conventions live in `.agents/team.md`; this skill is
the operating checklist for keeping the project coherent.

## Trigger conditions

- Updating the report, slides, experiment log, Kanban, or Gantt.
- Preparing a milestone, demo, or final submission.
- Handing work between the four roles.
- Deciding whether a task/PR is actually complete.
- Reconciling conflicting numbers, dates, or claims across artifacts.

## Sources of truth

| Artifact | Source of truth | Derived outputs |
| --- | --- | --- |
| Code behavior | `main` + tests + `configs/*.toml` | report method text, slides |
| Experiment results | `artifacts/<experiment-id>/` raw JSON/logs | committed compact summary, report tables |
| Experiment registry | `experiments/registry.csv` (create with the first run) | status views, report appendix |
| Narrative | `report/` | slides, abstract, README |
| Schedule + tasks | `planning/plan.csv` | generated `planning/gantt.md`, `planning/kanban.md` |

If two artifacts disagree, stop and reconcile at the source. Do not patch the
report or slides independently. Do not hand-edit generated Gantt/Kanban views;
change `planning/plan.csv` and run `make plan`.

## Experiment identity

Every run gets an immutable ID, e.g. `EXP-2026-11-03-rpca-w01`.
Record at minimum:

```text
exp_id, owner, question/hypothesis, git commit, branch, dirty flag
dataset + split manifest hash, config path, seed(s), command
status (planned/running/done/failed/abandoned), result artifact path
key outcome, failures, decision, report/slide link
```

Failures and abandoned runs stay in the registry with a reason. Deleting an
inconvenient run is not allowed.

## Synchronization workflow

1. **Before the run:** add/update the task in `planning/plan.csv` (owner,
   milestone, acceptance) and run `make plan`; create the registry row and
   state the hypothesis, acceptance check, and expected artifact.
2. **During the run:** record the exact command and config. Do not edit the
   report with preliminary numbers unless clearly marked `preliminary` and
   linked to the run.
3. **After the run:** store raw artifacts; derive summary JSON/CSV with a
   script. Update the registry status and the experiment log.
4. **Report:** pull numbers from the summary artifact. Add the experiment ID
   and artifact path in a comment or appendix. If a table is generated, do not
   hand-edit it.
5. **Slides:** regenerate or copy from the same summary artifact. Keep the
   report and slides numerically identical; slides may omit detail but not
   change values.
6. **Kanban:** move to Review/Done only after the applicable definition of done
   is met. Link the PR and artifact.
7. **Gantt:** update progress and forecast only when a milestone/date changes;
   record the reason for slips.
8. **Weekly sync:** compare registry, report, slides, Kanban, and Gantt. Fix
   drift immediately.

## Experiment log entry template

```markdown
### EXP-YYYY-MM-DD-short-name
- Owner: R?
- Question / hypothesis:
- Commit / branch / config:
- Data + split manifest:
- Command:
- Result artifact:
- Outcome (including failures, seeds, non-convergence):
- Decision / next step:
- Report/slides link:
- [verify] items:
```

## Kanban card template

```text
Title:
Task ID (planning/plan.csv):
Owner: R?
Area: core / audio-eval / svd-perf / lean / integration
Question:
Acceptance check (command + expected artifact):
Dependencies / blockers:
Reviewer:
PR / artifact links:
Gantt milestone:
```

Columns: `Backlog -> Ready -> In Progress -> Review -> Blocked -> Done`.
Keep one primary item per person in progress. A card in Review has a runnable
artifact and a reproduction command.

## Gantt and milestones

- Milestones follow `planning/plan.csv`: M0 scope; M1 data/front-end/eval;
  M2 classical RPCA/masks; M3 weighted RPCA and Lean foundations; M4 SVD
  variants and decomposition proofs; M5 stability/tuning/Lean audit; M6
  CI/report/slides/final review. Adjust dates in the CSV, not the generated
  views, but keep the Lean audit and final test run on the critical path.
- Each milestone has an entry/exit criterion and a named owner, not just a
  date.
- The Gantt is a forecast, not evidence. Do not mark a milestone complete
  because the date passed.
- Show dependencies explicitly: evaluation needs a frozen pipeline; final
  numbers need a frozen test manifest; report submission needs the Lean trust
  statement and all `[verify]` items resolved or disclosed.

## Four-person handoffs

Use the handoff template in `.agents/team.md`. Role-specific minimums:

| From -> To | Must include |
| --- | --- |
| R1 -> R2/R4 | weighted-RPCA/stability algorithm, config, output contract, tests, `[verify]` list |
| R1 -> R2/R3/R4 | Lean theorem inventory, assumptions, `#print axioms`, trust boundary |
| R2 -> R1/R4 | classical RPCA/SVD backend, rank/tolerance, residual/accuracy, fallback behavior |
| R3 -> R4 | dataset/split manifest, audio/mask settings, metrics, per-track raw results |
| R4 -> all | report/slide paths, benchmark configuration, generating scripts, exact reproduction command |

Rules:

- Hand off a runnable artifact and a command that was actually executed.
- Reviewers check the artifact, not just the description.
- If a handoff reveals a missing dependency, create a blocker card rather than
  silently widening the PR.
- Reassign ownership by editing `.agents/team.md` and `planning/plan.csv`;
  do not leave two owners for the same files.

## Definition of done (delivery view)

A task is done only when all applicable items hold:

1. Acceptance check passed; command and output are recorded.
2. Code/config/test changes reviewed by the required role.
3. Raw result artifact exists; summary is generated from it.
4. Registry, experiment log, and Kanban are updated.
5. Report and slides that depend on the result are updated together and agree.
6. Gantt/milestone impact is recorded.
7. `[verify]` items are resolved or explicitly disclosed.
8. Lean changes pass `make lean` / `./scripts/check_lean.sh` (build plus
   sorry/axiom audit); the trust statement is updated if the model/code
   boundary changed.
9. No generated build artifacts, credentials, or unlicensed data are committed.
10. Human-facing documents remain English; `make english` passes.
11. A teammate can reproduce the result from the handoff without asking the
    author for missing steps.

## Drift checks before submission

- Every reported number has an experiment ID and artifact path.
- Every figure is generated by a committed script from a stored artifact.
- Every citation resolves and is not invented; DOIs/URLs checked.
- Every dataset and metric has a licence/definition note.
- Report, slides, and abstract use the same method names and values.
- Lean claims state exactly what is proved and what is not.
- `make english` reports no Cyrillic prose in human-facing repository files.
- Placeholders (`TBD`, `TODO`, `[verify]`) are intentional, visible, and
  assigned; none are silently shipped as final claims.

## Outputs

- Updated registry, experiment log, Kanban, and Gantt.
- Handoff notes with reproduction commands and review focus.
- A synchronized report/slides state tied to the same result artifacts.
- A visible list of blockers and `[verify]` items.

## Definition of done

- The six artifacts (code/raw results/committed summaries/registry/report/
  slides) agree.
- Every claim is traceable; every handoff is runnable and reviewed.
- Milestones reflect evidence, not calendar dates.
- No fabricated or orphaned numbers remain.
