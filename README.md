# Singing Voice Separation via Robust Principal Component Analysis

A numerical linear algebra project on separating singing voice from musical
accompaniment in a single audio recording using **Robust PCA (RPCA)**, weighted
RPCA, and accelerated SVD variants.

The main paper to reproduce and extend is:

> Li, F., Hu, Y., Wang, L. (2023). *Unsupervised Single-Channel Singing Voice
> Separation with Weighted Robust Principal Component Analysis Based on
> Gammatone Auditory Filterbank and Vocal Activity Detection.* Sensors, 23(6), 3015.
> DOI: [10.3390/s23063015](https://doi.org/10.3390/s23063015).

## Contents

- [Objective](#objective)
- [Team](#team)
- [Repository structure](#repository-structure)
- [Installation](#installation)
- [Dependencies and versions](#dependencies-and-versions)
- [Dependency profiles](#dependency-profiles)
- [Using each project subpart](#using-each-project-subpart)
- [Common commands](#common-commands)
- [Updating dependencies](#updating-dependencies)
- [Planning and tracking](#planning-and-tracking)
- [Lean 4 verification](#lean-4-verification)
- [Report and slides](#report-and-slides)
- [Documentation](#documentation)
- [Experiment principles](#experiment-principles)
- [Expected deliverables](#expected-deliverables)
- [Troubleshooting](#troubleshooting)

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
| A | weighted RPCA, numerical stability, parameter ablations, Lean 4 verification |
| O | classical RPCA and full/partial/randomized/adaptive SVD backends |
| L | STFT/ISTFT, masks, datasets, metrics, gammatone/harmonic/VAD extensions |
| K | integration, controlled benchmarks, reproducibility, report, slides, planning |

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
├── scripts/                 # plan, version, English-policy, and Lean checks
├── slides/                  # Typst slide template and starter deck
├── src/voice_separation/    # Python package scaffold
├── tests/                   # tests
├── .python-version          # pinned Python interpreter
├── flake.nix                # reproducible Nix development environment
├── flake.lock               # exact Nix input revision
├── Makefile                 # project command shortcuts
├── pyproject.toml           # Python metadata and dependency constraints
└── uv.lock                  # exact resolved Python dependency graph
```

## Installation

### Version authority

Use these files as the source of truth:

| File | What it controls |
|---|---|
| `.python-version` | Python interpreter used by `uv` |
| `pyproject.toml` | supported Python versions and dependency constraints |
| `uv.lock` | exact Python package versions and hashes |
| `flake.lock` | exact `nixpkgs` revision used by the Nix toolchain |
| `README.md` | tested version snapshot and usage instructions |

The checked-in lockfiles are authoritative. Do not manually edit `uv.lock` or
`flake.lock`.

### Option A: Nix flake (recommended when Nix is available)

The flake provides the complete system toolchain and points `uv` at the Nix
Python interpreter. Its `nixpkgs` revision and package choices follow the
existing `/home/minor/nixos` configuration:

- Python 3.12.16;
- `uv` 0.13.9;
- Typst 0.15.1;
- Lean 4.35.0 and Lake 5.0.0;
- FFmpeg 9.0.2;
- Poppler utilities 26.11.0;
- Git, Make, a C compiler, `pkg-config`, and `libsndfile`;
- `typstyle`, `tinymist`, and `nixfmt` for Typst/Nix editing.

Prerequisite: Nix with flakes enabled. The environment was tested with Nix
2.35.6 on `x86_64-linux`. The flake also exposes outputs for `aarch64-linux`
and `aarch64-darwin`; the pinned `nixpkgs` revision no longer supports
`x86_64-darwin`.

```bash
git clone <repository-url>
cd voice-separation

nix develop
make install
make versions
make test
make lint
```

`nix develop` sets:

```text
UV_PYTHON=<Nix Python 3.12.16>
UV_PYTHON_DOWNLOADS=never
UV_PROJECT_ENVIRONMENT=$PWD/.venv
```

Therefore, `make install` does not download another Python interpreter. It
still needs network access on the first run to download the locked Python
wheels from PyPI. Later runs can use the local `uv` cache.

Useful Nix commands:

```bash
# Enter the shell and run one command without keeping an interactive shell.
nix develop --command make test

# Build the system-tool bundle.
nix build .#toolchain

# Run pure checks for English policy, planning, lockfile, Lean, report, slides.
nix flake check

# Format flake.nix.
nix fmt
```

`nix flake check` does not install the Python scientific stack. Python package
installation remains managed by `uv` through `uv.lock`.

### Option B: `uv` without Nix

Install the following tools:

| Tool | Tested version | Required for |
|---|---:|---|
| Python | 3.12.16 | project runtime |
| `uv` | 0.13.9 | environment and lockfile management |
| Git | 2.56.0 | version control |
| GNU Make | 4.4.1 | convenient project commands; optional |
| Typst | 0.15.1 | report and slides |
| Lean/Lake | 4.35.0 / 5.0.0 | formal verification |
| FFmpeg | 9.0.2 | optional compressed-audio support |
| Poppler `pdftotext` | 26.11.0 | optional PDF text checks |

Recent versions should generally work, but the versions above are the tested
snapshot. Typst and Lean are only required for their corresponding subprojects.

Install `uv` with its official installer:

```bash
# Linux and macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows PowerShell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Then install the project:

```bash
git clone <repository-url>
cd voice-separation

uv python install 3.12.16
uv sync --all-extras --locked
make versions
make test
make lint
```

`uv` reads `.python-version`, creates `.venv`, installs the project in editable
mode, and uses the exact package graph from `uv.lock`. You do not need to
activate `.venv`; use `uv run` or the Make targets.

Install Typst and Lean using the detailed instructions in:

- `report/README.md` for Typst;
- `slides/README.md` for Typst;
- `proofs/README.md` for Lean/`elan`.

### Option C: `pip` fallback

Use this only when `uv` cannot be used. It follows `pyproject.toml` constraints
but does not enforce the exact `uv.lock` versions.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[audio,metrics,plots,dev]'
```

On Windows PowerShell, activate with:

```powershell
.venv\Scripts\Activate.ps1
```

If `uv` is available only to export the locked requirements, a closer `pip`
installation is:

```bash
uv export --all-extras --no-hashes --format requirements.txt \
  > /tmp/voice-separation-requirements.txt
python -m pip install -r /tmp/voice-separation-requirements.txt
```

The `uv` workflow is preferred because it verifies the lockfile and keeps the
environment consistent.

## Dependencies and versions

### Direct Python dependencies

The exact versions below are the resolved versions for the pinned Python 3.12.16
environment. The complete platform-specific graph, including hashes, is in
`uv.lock`.

| Package | Constraint | Locked version | Purpose | Main users |
|---|---|---:|---|---|
| `numpy` | `>=1.26` | 2.5.5 | arrays, masks, dense SVD, randomized linear algebra | O, A, L |
| `scipy` | `>=1.11` | 1.18.1 | scientific computing, signal processing, sparse operations | O, A, L |
| `soundfile` | `>=0.12` | 0.14.0 | WAV/FLAC reading and writing | L, K |
| `librosa` | `>=0.10` | 1.0.1 | STFT/ISTFT, resampling, audio utilities | L |
| `mir_eval` | `>=0.8` | 0.8.2 | SDR/SIR/SAR and related evaluation metrics | L, K |
| `matplotlib` | `>=3.8` | 3.11.2 | experiment and diagnostic plots | L, A, K |
| `pytest` | `>=8` | 9.2.0 | tests | all |
| `ruff` | `>=0.6` | 0.17.6 | linting and formatting checks | all |

`setuptools>=69` is the build backend requirement. `uv` builds the editable
project in an isolated build environment; it is not a runtime dependency.

### Important transitive Python dependencies

These are installed automatically and should not be added separately unless the
implementation directly imports them:

| Package | Locked version | Pulled by | Purpose |
|---|---:|---|---|
| `numba` | 0.68.1 | `librosa` | JIT-compiled numerical kernels |
| `llvmlite` | 0.50.0 | `numba` | LLVM bindings |
| `scikit-learn` | 1.9.1 | `librosa` | numerical utilities used by `librosa` |
| `soxr` | 1.2.0 | `librosa` | high-quality resampling |
| `joblib` | 1.6.0 | `librosa`, `scikit-learn` | caching and parallel helpers |
| `pooch` | 1.9.0 | `librosa` | downloadable data handling |
| `requests` | 2.34.2 | `pooch` | HTTP downloads |
| `cffi` | 2.1.1 | `soundfile` | native-library bindings |
| `pycparser` | 3.12 | `cffi` | C parser used by `cffi` |

Run `make versions` to inspect the versions visible in the current environment.
To export the complete resolved list:

```bash
uv export --all-extras --no-hashes --format requirements.txt
```

### System and document dependencies

| Tool | Tested version | Purpose | Installation source |
|---|---:|---|---|
| `uv` | 0.13.9 | Python environment and lockfile | official Astral installer or Nix |
| Git | 2.56.0 | version control | OS package manager or Nix |
| GNU Make | 4.4.1 | command shortcuts | OS package manager or Nix |
| Typst | 0.15.1 | report and slides | Nix, package manager, or official release |
| Lean | 4.35.0 | proofs | Nix or `elan` |
| Lake | 5.0.0 | Lean build system | bundled with Lean |
| FFmpeg | 9.0.2 | compressed audio and codec conversion | OS package manager or Nix |
| Poppler utilities | 26.11.0 | `pdftotext` and PDF inspection | OS package manager or Nix |
| `libsndfile` | 1.2.2 in the Nix shell | system audio backend/fallback | Nix or OS package manager |
| `typstyle` | 0.15.3 | Typst formatting | Nix |
| `tinymist` | 0.15.12 | Typst language server | Nix |
| `nixfmt` | 1.5.0 | Nix formatting | Nix |

The Python `soundfile` wheel normally bundles its native library. The Nix shell
also provides `libsndfile` for builds that use a system library.

### Dependencies not selected yet

The project does not currently pin a package for:

- gammatone/cochleagram construction;
- F0 or melody estimation;
- vocal activity detection;
- dataset downloading;
- experiment tracking.

These belong to future implementation tasks. Do not install them ad hoc. Choose
the package deliberately, document its licence and version, add it to the
appropriate optional dependency group, and update `uv.lock`.

## Dependency profiles

`uv sync` makes `.venv` match the selected profile. Selecting a smaller profile
can remove packages installed by a previous larger profile. Run `make install`
to return to the complete environment.

| Command | Installed extras | Intended use |
|---|---|---|
| `make install-core` | base only | RPCA/SVD mathematics and basic audio I/O |
| `make install-audio` | `audio` | STFT/ISTFT and audio preprocessing |
| `make install-evaluation` | `audio`, `metrics`, `plots` | datasets, separation metrics, figures |
| `make install-dev` | `dev` | tests and linting |
| `make install` | all extras | complete team environment |

Equivalent direct commands:

```bash
uv sync --locked
uv sync --locked --extra audio
uv sync --locked --extra audio --extra metrics --extra plots
uv sync --locked --extra dev
uv sync --all-extras --locked
```

## Using each project subpart

The Python package is currently a scaffold: it has no experiment CLI yet. The
commands below describe the available workflows and the intended dependency
profiles; they do not imply that an RPCA implementation already exists.

### A — weighted RPCA, stability, and Lean verification

Recommended profile:

```bash
make install-dev
```

Useful commands:

```bash
uv run --locked --extra dev pytest
uv run --locked --extra dev ruff check .
make lean
```

Responsibilities include:

- the weighted singular-value objective and its nonconvex caveats;
- convergence and conditioning diagnostics;
- numerical-stability and parameter-ablation studies;
- Lean 4 exact-arithmetic proofs and the axiom audit.

The weighted penalty is implemented in
`src/voice_separation/weighted_rpca.py`; see [WRPCA-01](docs/wrpca-01.md).
Stability and ablation studies remain planned.

Primary paths:

- `src/voice_separation/` — weighted-RPCA implementation and planned stability modules;
- `tests/` — numerical and invariant tests;
- `proofs/` — Lean 4 exact-arithmetic model;
- `docs/lean-verification.md` — proof scope and trust boundary.

Lean does not require the Python scientific dependencies. The Nix shell uses
its pinned Lean 4.35.0 directly; non-Nix users can install it through `elan`.

### O — classical RPCA and SVD backends

Recommended profile:

```bash
make install-dev
```

The base dependencies provide NumPy/SciPy. Planned responsibilities include:

- classical IALM/RPCA with full SVD and singular-value thresholding;
- partial/truncated SVD;
- randomized range finding, oversampling, and power iterations;
- adaptive rank, subspace residual checks, and full-SVD fallback;
- backend-level approximation and convergence tests.

Primary paths:

- `src/voice_separation/` — planned classical-RPCA and SVD modules;
- `tests/` — backend correctness and numerical invariants;
- `configs/experiment.example.toml` — SVD/RPCA configuration template;
- `docs/research-questions.md` — SVD research questions and experiment matrix.

For backend benchmarks, explicitly record thread settings and BLAS/LAPACK
implementation. For example, a single-thread run can be requested with:

```bash
OMP_NUM_THREADS=1 \
OPENBLAS_NUM_THREADS=1 \
MKL_NUM_THREADS=1 \
uv run --locked --extra dev python <benchmark-command>
```

Do not assume that one thread setting is optimal. K must use the same setting
for all methods in a controlled comparison and record it in the manifest.

### L — audio front-end and evaluation

Recommended profile:

```bash
make install-evaluation
```

This installs `librosa`, `mir_eval`, and `matplotlib` in addition to the base
dependencies. Planned responsibilities include:

- dataset manifests, licences, checksums, and split hygiene;
- STFT/ISTFT and magnitude/complex spectrogram handling;
- soft and complementary masks;
- gammatone/cochleagram and harmonic/VAD mask extensions;
- SDR/SIR/SAR/SI-SDR evaluation;
- listening checks and result plots.

Primary paths:

- `src/voice_separation/` — planned audio/evaluation modules;
- `configs/experiment.example.toml` — configuration template;
- `docs/research-questions.md` — evaluation protocol and experiment matrix.

Dataset archives are versioned with Git LFS; extracted audio stays under the
ignored `data/` directory. Fetch and extract them with:

```bash
make data-fetch
make data-extract
```

`docs/datasets.md` records the archives, sizes, SHA-256 checksums, sources,
licence constraints, and the tracked split inventory. Do not add extracted
audio to Git; see that file before adding another dataset.

### K — integration, benchmarking, report, slides, and planning

Recommended profile:

```bash
make install
```

Useful commands:

```bash
make versions
make plan
make english
make report
make slides
make test
make lint
```

Planned responsibilities include:

- integrating the audio, RPCA, weighted-RPCA, and SVD components;
- orchestrating the controlled quality/runtime/memory benchmark matrix;
- enforcing identical preprocessing, masks, stopping rules, hardware, and
  thread settings across compared methods;
- maintaining experiment manifests and reproduction commands;
- synchronizing the report, slides, Kanban, and Gantt.

Primary paths:

- `planning/plan.csv` — task source of truth;
- `planning/gantt.md` and `planning/kanban.md` — generated views;
- `report/` and `slides/` — Typst deliverables;
- `configs/` — experiment configuration;
- `.agents/` — project-local agent workflows.

### Lean-only work

```bash
nix develop
make lean
```

Outside Nix, install the pinned toolchain with `elan` as described in
`proofs/README.md`, then run `make lean`.

### Report and slides only

```bash
nix develop
make report
make slides
```

Outside Nix, install Typst 0.15.1 and use the same Make targets. Fonts are
bundled in `report/fonts/` and `slides/fonts/`.

### Planning only

The planning renderer uses only the Python standard library:

```bash
python scripts/render_plan.py
```

## Common commands

| Command | Description |
|---|---|
| `make install` | install every locked Python extra |
| `make install-core` | install only base dependencies |
| `make install-audio` | install base + `librosa` |
| `make install-evaluation` | install audio, metrics, and plotting dependencies |
| `make install-dev` | install tests and linting dependencies |
| `make lock-check` | verify `pyproject.toml` and `uv.lock` agree |
| `make versions` | print Python, package, and system-tool versions |
| `make test` | run tests with all locked extras |
| `make lint` | run Ruff with all locked extras |
| `make english` | reject Cyrillic prose in human-facing files |
| `make plan` | regenerate Gantt and Kanban views |
| `make lean` | build Lean proofs and run the axiom audit |
| `make report` | compile `report/main.typ` |
| `make slides` | compile `slides/slides.typ` |
| `nix develop` | enter the complete Nix toolchain shell |
| `nix flake check` | run pure Nix checks |
| `nix fmt` | format `flake.nix` |

## Updating dependencies

### Python dependencies

Use `uv` to update both `pyproject.toml` and `uv.lock`:

```bash
# Add a required runtime dependency.
uv add <package>

# Add a dependency to the audio extra.
uv add --optional audio <package>

# Add a development dependency.
uv add --optional dev <package>
```

After any dependency change:

```bash
uv lock
make lock-check
make install
make test
make lint
```

To upgrade one locked package deliberately:

```bash
uv lock --upgrade-package <package>
uv sync --all-extras --locked
make test
```

Commit `pyproject.toml`, `uv.lock`, and any README/version-table changes
together. Do not commit `.venv/`.

### Nix toolchain

The flake currently pins the same `nixpkgs` revision used by `/home/minor/nixos`.
Updating it can change Python, Typst, Lean, FFmpeg, and other tool versions.

```bash
nix flake update
nix fmt
nix flake check
```

After a Nix update, inspect `make versions`, update the version tables in this
README, and rerun the report, slides, Lean, and Python checks.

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
- `docs/rpca-01.md` — classical IALM/full-SVT baseline interface and evidence;
- [RPCA-02 synthetic validation](docs/rpca-02.md) - planted recovery, structural failures, and input-scale sensitivity;
- `docs/wrpca-01.md` — weighted singular-value penalty, reweighting,
  nonconvexity caveats, and paper deviations;
- [BENCH-01 reduced-scope pipeline benchmark](docs/bench-01.md) — held-out
  MUSDB18 test comparison of default and preconditioning arms; SVD-backend
  and weighted-RPCA real-audio comparisons remain untested;
- [Optional row scaling and input normalization](docs/preconditioning-pipeline.md)
  — opt-in pipeline/CLI settings and objective interpretation;
- `docs/lean-verification.md` — formal-verification scope and roadmap;
- `docs/references.md` — starter bibliography.

## Experiment principles

- record the commit, config, dataset subset, seed, command, hardware, and output;
- record Python/package/tool versions and BLAS thread settings;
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

## Troubleshooting

### `uv` selects the wrong Python

Check:

```bash
cat .python-version
uv python find
uv run --locked python --version
```

The expected version is Python 3.12.16. Install it with
`uv python install 3.12.16`, or enter the Nix shell, which supplies it directly.

### `.venv` was created by a different Python installation

This can happen when switching between Nix and non-Nix workflows:

```bash
rm -rf .venv
make install
```

### `pytest` or `ruff` is missing

Install the development extra:

```bash
make install-dev
```

For the complete environment, use `make install`.

### `uv.lock` is out of date

Run:

```bash
uv lock
make lock-check
make install
```

Do not use `--frozen` to hide an intentional dependency change.

### Audio file cannot be decoded

Prefer WAV or FLAC for experiments. For MP3/AAC and other compressed formats,
install FFmpeg and verify that it is on `PATH`.

### Typst reports a missing font

Use the project Make targets; they pass the bundled font directories:

```bash
make report
make slides
```

### Lean reports a toolchain mismatch

The Nix shell supplies Lean 4.35.0 and does not need `elan`. Outside Nix, use
`elan` and the pinned `proofs/lean-toolchain`. See `proofs/README.md`.

### `make english` reports third-party package text

The checker excludes `.venv/`, `.lake/`, `result`, and other local build
directories. If it reports a tracked project file, translate that file to
English rather than adding an exception.

### Nix shell works but Python packages are missing

`nix develop` installs system tools, not the Python package environment. Run:

```bash
make install
```

The first Python synchronization requires network access to PyPI.
