# Singing Voice Separation via Robust Principal Component Analysis

A numerical linear algebra project on separating singing voice from musical
accompaniment in a single audio recording using **Robust PCA (RPCA)**, weighted
RPCA, and accelerated SVD variants.

The main paper to reproduce and extend is:

> Li, F., Hu, Y., Wang, L. (2023). *Unsupervised Single-Channel Singing Voice
> Separation with Weighted Robust Principal Component Analysis Based on
> Gammatone Auditory Filterbank and Vocal Activity Detection.* Sensors, 23(6), 3015.
> DOI: [10.3390/s23063015](https://doi.org/10.3390/s23063015).

## Objective

Given the mixture

```text
x[n] = v[n] + a[n]
```

the goal is to recover the vocal `v[n]` and accompaniment `a[n]`. After the
STFT, the magnitude spectrogram `M = |X|` is approximately decomposed as

```text
M ≈ L + S,
```

where `L` is a low-rank component and `S` is a sparse component. The project
investigates:

1. classical RPCA/IALM with full SVD;
2. weighted RPCA and the extensions proposed in the source paper;
3. partial/truncated, randomized, and adaptive-rank SVD;
4. separation quality, runtime/memory, and numerical stability;
5. formal verification of selected exact statements in Lean 4.

Important: `|V + A| ≠ |V| + |A|` in general, and theorems about an exact model
do not automatically prove the correctness of a floating-point implementation.

## Team

| Member | Primary area |
|---|---|
| A | RPCA mathematics, convergence, Lean 4 verification |
| O | STFT/ISTFT, masks, datasets, metrics, audio checks |
| L | full/partial/randomized/adaptive SVD and performance |
| K | integration, reproducibility, report, slides, planning |

Roles can be reassigned in `planning/plan.csv` and `planning/team-plan.md`.

## Repository structure

```text
.
├── .agents/                 # project-local instructions and agent skills
├── configs/                 # example experiment configurations
├── docs/                    # project description, questions, Lean scope, references
├── planning/                # CSV plan, roles, Gantt, and Kanban
├── proofs/                  # Lean 4 / Lake proof project
├── report/                  # Typst report template and starter
├── scripts/                 # plan rendering and Lean audit
├── slides/                  # Typst slide template and starter deck
├── src/voice_separation/    # Python package
├── tests/                   # tests
├── Makefile
└── pyproject.toml
```

## Quick start

Python 3.11+, `uv`, and Git are required. Typst and Lean are only needed for
their respective artifacts.

```bash
make install
make test
make lint
make english
```

`make english` scans human-facing text files and rejects Cyrillic prose, helping
prevent non-English documents from being reintroduced.

Equivalent commands:

```bash
uv venv
uv pip install -e '.[audio,metrics,plots,dev]'
uv run pytest
uv run ruff check .
```

The algorithmic implementation is currently only planned; the package contains
a scaffold. Do not download datasets into Git: local data and experiment
outputs are ignored.

## Planning and tracking

`planning/plan.csv` is the single editable source of tasks. It generates:

- `planning/gantt.md` — Mermaid Gantt chart;
- `planning/kanban.md` — Kanban board with statuses, owners, dependencies, and
  acceptance criteria.

After editing the CSV, run:

```bash
make plan
# or
python scripts/render_plan.py
```

Supported statuses are `Backlog`, `Ready`, `In Progress`, `Review`, `Blocked`,
and `Done`. Weeks are relative; calendar dates can be added after the semester
schedule is confirmed. The CSV can also be imported into GitHub Projects or
GitHub Issues.

## Lean 4 verification

`proofs/` contains a separate Lake project. It starts with small exact theorems
about soft thresholding, residuals, and complementary masks.

```bash
make lean
# or
./scripts/check_lean.sh
```

The audit rejects `sorry`, `admit`, project-declared `axiom`, `unsafe`,
`@[extern]`, `implemented_by`, and `native_decide`; builds the library; prints
theorem axioms; and fails on `sorryAx` or an axiom outside the allowlist.

Scope, limitations, and the proof roadmap are documented in
`proofs/README.md` and `docs/lean-verification.md`.

## Report and slides

The report and slide templates are adapted to this project and use Typst.

```bash
make report   # report/main.pdf
make slides   # slides/slides.pdf
```

Typst installation, live preview, fonts, and troubleshooting are documented in:

- `report/README.md`;
- `slides/README.md`.

Generated PDFs are not committed.

## Documentation

- `docs/project-description.md` — detailed problem statement and methods;
- `docs/research-questions.md` — hypotheses and experiment matrix;
- `docs/lean-verification.md` — formal-verification scope and roadmap;
- `docs/references.md` — starter bibliography.

## Experiment principles

- record the commit, config, dataset subset, seed, command, hardware, and output;
- compare methods with identical preprocessing, masks, and stopping policy;
- measure quality, runtime, memory, and numerical diagnostics separately;
- log failed runs and full-SVD fallbacks;
- do not tune parameters on the test set;
- do not attribute results or proofs to the paper or Lean that do not exist.

## Expected deliverables

1. a reproducible classical RPCA baseline;
2. an implementation and ablation of weighted RPCA and the source-paper
   extensions;
3. a controlled comparison of SVD backends using quality/runtime/memory metrics;
4. a report and presentation written in Typst;
5. a small, honestly scoped kernel of formally verified statements in Lean 4.
