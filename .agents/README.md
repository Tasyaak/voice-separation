# Project-local agent configuration

This directory holds instructions for coding agents working on the
Singing Voice Separation via Robust PCA project. It is intentionally
project-local: nothing here changes global agent configuration.

Reference paper: Li, Hu & Wang (2023), *Unsupervised Single-Channel Singing
Voice Separation with Weighted Robust Principal Component Analysis Based on
Gammatone Auditory Filterbank and Vocal Activity Detection*, Sensors 23(6):3015,
DOI [10.3390/s23063015](https://doi.org/10.3390/s23063015).
Anything attributed to the paper that has not been checked against the
PDF/DOI must be labelled `[verify]`.

## Layout

```text
.agents/
├── README.md                         this file
├── team.md                           four roles, ownership, review and handoff rules
└── skills/
    ├── rpca-svs/SKILL.md             magnitude-RPCA, IALM, SVT, masks, ISTFT
    ├── numerical-svd/SKILL.md        full/truncated/randomized/adaptive SVD
    ├── lean-verification/SKILL.md    Lean 4 model, proofs, Mathlib, trust audit
    ├── audio-separation-evaluation/SKILL.md
    │                                 datasets, metrics, runtimes, reproducibility
    ├── project-delivery/SKILL.md     report/slides/log/Kanban/Gantt synchronisation
    └── typst-delivery/SKILL.md       Typst compile and delivery hygiene
```

Each `SKILL.md` follows the common agent-skill convention:

```yaml
---
name: <lowercase-kebab-case, matches the directory name>
description: <when to load this skill and what it covers>
---
```

Skills are instructions, not code. They assume the repository root as the
working directory. Load a skill by reading its file before starting work in
that area.

## How to use this directory

1. Start with `.agents/team.md` to identify who owns the area you are about
   to touch. If you are an agent acting on someone's behalf, state the role
   and branch you are working on.
2. Load the one or two skills that match the task. Do not load all six unless
   the task genuinely spans them.
3. Follow the skill's workflow, validation invariants, outputs, and definition
   of done. A task is not done because code exists; it is done when the
   checks in the skill pass and the evidence is committed or linked.
4. Keep numerical claims and experimental results traceable to a command,
   configuration, and raw output. Never write plausible-looking numbers.
5. When a statement depends on the paper, a dataset licence, a metric
   implementation, or the environment, mark it `[verify]` and say what must
   be checked.

## Working agreement

- The repository is a working scaffold: `src/`, `proofs/`, `report/`, `slides/`,
  `planning/`, and `configs/` may exist and evolve. Paths in the skills are
  conventions; check the actual tree before assuming a file exists.
- Do not commit generated outputs unless the delivery policy explicitly says
  so. Prefer reproducible scripts plus small manifests and logs.
- Do not edit outside your ownership boundary without a handoff. Cross-cutting
  changes need a reviewer from the affected area.
- Do not run experiments on the final test split while tuning. See the
  evaluation skill.
- Use `[verify]` for uncertain paper details, licences, dataset splits, or
  metric settings. Remove the marker only after checking the source.
- No fabricated results, citations, parameter values, or dataset statistics.
- Keep all human-facing documents in English. Run `make english` before
  committing documentation, report, slide, planning, or agent-instruction changes.

## Ownership at a glance

| Area | Primary owner | Typical paths |
| --- | --- | --- |
| Weighted RPCA, stability, and Lean verification | Role 1 (A) | weighted/stability modules, `proofs/`, `scripts/check_lean.sh`, `docs/lean-verification.md` |
| Classical RPCA and SVD backends | Role 2 (O) | IALM/full SVD, partial/randomized/adaptive SVD modules and tests |
| Audio front-end and evaluation | Role 3 (L) | STFT/masks, `data/manifests/`, metrics, gammatone/harmonic/VAD extensions |
| Integration, benchmarking, and reporting | Role 4 (K) | pipeline, `benchmarks/`, `configs/`, `planning/`, `report/`, `slides/` |

Final ownership and reassignment live in `.agents/team.md`. The table above
is only a summary. Paths are proposed defaults and should be adjusted once the
project structure is fixed. Lean verification is a first-class track: the
formal model, trust boundary, axiom audit, and CI gate are project
deliverables, not optional extras.

## Adding or changing skills

- Keep one skill per coherent workflow.
- Put trigger conditions near the top, followed by a short workflow.
- Add concrete validation commands/invariants and an explicit definition of
  done.
- Prefer checklists and templates over long prose.
- If a skill encodes a paper-specific choice, label it `[verify]` until the
  choice is confirmed from the paper.
