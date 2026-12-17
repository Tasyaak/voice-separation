# Report — Singing Voice Separation via Robust PCA

**Singing Voice Separation via Robust Principal Component Analysis.**

This directory contains the compiled-source course report built on the Typst
port of the Skoltech thesis template (`skthesis.typ`). The report is written in
English; the bundled CMU Serif fonts also include Cyrillic coverage. It reports
verified results from the repository experiments, including the synthetic
RPCA/SVD studies, DSD100 validation smoke test, held-out MUSDB18 BENCH-01
benchmark, limitations, and the bounded Lean 4 audit.

## Files

| Path | Purpose |
| --- | --- |
| `main.typ` | Report source (edit this) |
| `skthesis.typ` | Skoltech-style template, adapted to thread cover labels, `lang`, `chapter-supplement`, and localized front-matter list titles |
| `references.bib` | Bibliography (source paper + foundational references) |
| `fonts/` | Bundled CMU Serif TTFs (`cmun*.ttf`) and `LICENSE.txt` |
| `images/sklogo-eps-converted-to.pdf` | Skoltech logo used on the title page |
| `main.pdf` | Build output; intentionally ignored by Git (see `.gitignore`) |

## Install Typst

Check the current version first:

```sh
typst --version
```

The template was checked with Typst 0.15.1. Any reasonably recent Typst 0.12+
should work; if a command or package changes, prefer the current official
documentation.

### Package managers

**macOS / Linuxbrew**

```sh
brew install typst
```

**Windows**

```powershell
winget install --id Typst.Typst
# or
scoop install typst
```

**Linux**

Use your distribution package if it exists (`typst` in apt/dnf/pacman on
recent distributions), or use Nix:

```sh
nix profile install nixpkgs#typst
# one-off without installing:
nix shell nixpkgs#typst --command typst --version
```

**Cargo (any OS, requires a Rust toolchain)**

```sh
cargo install --locked typst-cli
```

### GitHub release (no package manager)

1. Open <https://github.com/typst/typst/releases>.
2. Download the archive for your OS and architecture.
3. Extract it and put the `typst` executable on `PATH`.
4. Verify with `typst --version`.

On Windows, the release archive contains `typst.exe`; add its directory to
`PATH` or call it by full path. On macOS/Linux, make it executable if needed:
`chmod +x typst`.

## Compile

Compile from this `report/` directory:

```sh
cd report
typst compile --font-path fonts main.typ main.pdf
```

For a different output path (for example, outside the repository):

```sh
typst compile --font-path fonts main.typ /tmp/voice-separation-report.pdf
```

From the repository root, the equivalent is:

```sh
typst compile --font-path report/fonts report/main.typ report/main.pdf
```

The `--font-path fonts` flag is required because the template uses the bundled
CMU Serif family. Without it Typst may report `unknown font family: cmu serif`.

Current checked build: Typst 0.15.1, exit code 0, 22 pages, no diagnostics.

Windows PowerShell uses the same arguments:

```powershell
cd report
typst compile --font-path fonts main.typ main.pdf
```

## Preview / watch

Typst recompiles the PDF on every save:

```sh
typst watch --font-path fonts main.typ main.pdf
```

Keep `main.pdf` open in a PDF viewer that reloads changed files. The Typst CLI
does not need a separate preview server for this workflow. To produce images
instead of a PDF (for slides or a quick check):

```sh
typst compile --format png --font-path fonts main.typ "page-{p}.png"
```

## Export PDF

`typst compile` writes a PDF directly; there is no separate export step:

```sh
typst compile --font-path fonts main.typ main.pdf
```

The default output name when the second path is omitted is `main.pdf`. To
export a PDF under a different name, pass the target path explicitly:

```sh
typst compile --font-path fonts main.typ voice-separation-report.pdf
```

## Keep generated PDFs out of Git

`report/.gitignore` ignores build outputs in this directory while keeping the
logo asset:

```gitignore
/main.pdf
/*.pdf
/*.png
*.aux
*.log
*.toc
```

If a generated PDF was already tracked, remove it from the index without
deleting the local file:

```sh
git rm --cached main.pdf
```

Do not ignore `images/*.pdf` or `fonts/*.ttf`; they are source assets needed for
reproducible builds.

## Missing fonts and character coverage

The report sets `CMU Serif`, supplied by the four TTFs in `fonts/`.

Check what Typst sees:

```sh
typst fonts --font-path fonts | grep -i cmu      # macOS/Linux
typst fonts --font-path fonts | Select-String cmu # Windows PowerShell
```

Common fixes:

- **`unknown font family: cmu serif`** — add `--font-path fonts`, or install
  the bundled fonts system-wide.
- **Linux system-wide install:**

  ```sh
  mkdir -p ~/.local/share/fonts
  cp fonts/*.ttf ~/.local/share/fonts/
  fc-cache -f -v
  ```

- **macOS system-wide install:** copy `fonts/*.ttf` to `~/Library/Fonts/`.
- **Windows system-wide install:** select the TTFs in Explorer, choose
  *Install*, or copy them to `%LOCALAPPDATA%\Microsoft\Windows\Fonts`.
- **Missing glyphs** — CMU Serif covers Latin and Cyrillic. If you replace the
  font, choose a family with the required character coverage and set it in
  `main.typ` or in the `font:` argument passed to `thesis.with(...)`.
- **Wrong font in math** — Typst uses its own math font; changing the text font
  does not automatically change math glyphs. Keep the template defaults unless
  you have a specific reason to change them.

If a PDF viewer caches the old file, close and reopen it, or delete
`main.pdf` and run `typst compile` again.

## Lean 4 verification (optional)

The report contains a short, editable Lean 4 verification section. The actual
Lean project is `../proofs/`; it currently contains four small exact-arithmetic
theorems, not a verification of the full RPCA/SVD pipeline. Install the pinned
Lean toolchain with `elan`:

```sh
# Install elan (Lean version manager) on macOS/Linux
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh

# Windows: use the elan installer from https://github.com/leanprover/elan/releases
elan --version
lake --version
```

Then run the build and audit from the repository root:

```sh
make lean
# equivalent
./scripts/check_lean.sh
```

The audit rejects unfinished or trust-extending declarations, runs
`lake build`, prints theorem axioms, and fails on `sorryAx` or an axiom outside
the explicit allowlist. CI is not configured yet, so do not add a CI badge or a
broad “verified” claim. Keep formal statements synchronized with `main.typ`.

## Delivery workflow

1. Keep table and figure numbers synchronized with the committed artifacts in
   `experiments/`, `docs/`, and `experiments/registry.csv`.
2. Update `main.typ` when a result artifact changes; do not invent values.
3. Update the Lean section when `proofs/` gains, changes, or loses a theorem;
   keep the exact-model/floating-point boundary explicit.
4. Compile with Typst 0.15.1 before committing and confirm that `main.pdf` is
   not staged (generated PDFs are ignored).
5. Run `make english` and check that no placeholder or unresolved citation
   warning remains.
