---
name: typst-delivery
description: "Use when compiling or checking the Typst report and slides, managing citations and figures, cleaning build outputs, or preparing a PDF submission without committing generated artifacts."
---

# Typst report and slide delivery

Load this skill for the Typst-based report, slides, bibliography, figures, and
submission packaging. Keep numbers synchronized with the experiment artifacts
via `project-delivery`.

## Trigger conditions

- Editing `report/*.typ`, `slides/*.typ`, or shared Typst modules.
- Compiling, watching, or checking the PDF.
- Adding citations, figures, tables, or cross-references.
- Preparing a milestone PDF or final submission.
- Reviewing a PR that changes report/slide output.

## Layout and commands

Proposed layout; adjust once:

```text
report/
├── main.typ
├── skthesis.typ        template
├── references.bib      bibliography
├── fonts/              bundled CMU Serif fonts
├── images/             report figures/logo
└── main.pdf            generated, ignored by git

slides/
├── slides.typ
├── skoltech-slides.typ theme
├── assets/             brand assets and figures
├── fonts/              bundled Liberation Sans fonts
└── slides.pdf          generated, ignored by git
```

Use the real filenames above; do not create a parallel `report/build` tree.

Compile from the repository root with the bundled font path:

```bash
cd report && typst compile --font-path fonts main.typ main.pdf
cd ../slides && typst compile --font-path fonts slides.typ slides.pdf

# From the repository root (explicit paths):
typst compile --font-path report/fonts report/main.typ report/main.pdf
typst compile --font-path slides/fonts slides/slides.typ slides/slides.pdf
typst watch --font-path report/fonts report/main.typ report/main.pdf
```

`make report` and `make slides` are convenience targets; verify they pass
`--font-path` or that the template resolves its fonts. If a font is reported
missing, use the explicit commands above. `[verify]` flags such as
`--diagnostic-format short` against the pinned Typst version. The scaffold was
checked with Typst 0.15.1; record the version and all package versions. Do not
compile with absolute paths or paths that escape the repository root.

## Generated artifacts policy

- `report/main.pdf` and `slides/slides.pdf` are generated and ignored by git.
  PDFs are not source.
- Commit Typst sources, bibliography data, figure-generating scripts, and small
  data summaries. Do not commit caches, temporary PDFs, or extracted text.
- If the deliverable requires a PDF, produce it in CI or a release step from a
  clean checkout; attach it to the release/submission rather than tracking it
  as ordinary source, unless the course explicitly requires a committed PDF.
- Never hand-edit a generated table/figure. Regenerate it from the results
  artifact; if generation is not possible, record the manual step.
- Keep figure source (script + data hash) next to the generated image. A PNG
  without a generator is not reproducible evidence.

## Compile and check workflow

1. Remove stale PDFs (`rm -f report/main.pdf slides/slides.pdf`) and compile
   into the source-adjacent output paths.
2. Run the report and slides compile commands; capture stdout, stderr, and the
   exit code.
3. Treat warnings as review items. Unknown labels, missing citations, missing
   images, and font fallback warnings must be resolved or explicitly waived.
4. Check the PDF exists, has a plausible page count, and opens. Use
   `pdfinfo`/`pdftotext` if available to verify title/text extraction.
5. Check all `@label` references and `#cite` keys. Compile warnings are a
   minimum; a citation can render with a missing entry.
6. Verify figures exist at the referenced paths, are not stretched, and have
   captions that state the dataset, split, metric, aggregation, and `n`.
7. Diff report and slides against the generated results summary. Numbers must
   match.
8. Recompile after any citation/figure/number change; a successful earlier
   build does not validate the current source.

Command template for CI:

```bash
set -eu
tmp="$(mktemp -d)"
rm -f report/main.pdf slides/slides.pdf
typst compile --font-path report/fonts report/main.typ report/main.pdf \
  2> "$tmp/report.log"
typst compile --font-path slides/fonts slides/slides.typ slides/slides.pdf \
  2> "$tmp/slides.log"
test -s report/main.pdf
test -s slides/slides.pdf
# Fail on warnings if the pinned Typst version supports it, or grep the log
# for known error/warning markers and review every hit.
grep -iE 'warning|error|unknown|missing|citation' "$tmp"/*.log || true
```

## Citations

- Use one bibliography source and one citation style. Do not mix hand-written
  references with generated ones.
- Prefer DOIs or stable URLs. The paper is DOI `10.3390/s23063015`; verify the
  metadata before citing.
- Cite datasets, software (NumPy/SciPy/librosa/museval, Typst packages), and
  methods where appropriate. Do not cite a paper for a claim it does not make.
- Never invent a citation, author list, year, or DOI. If a source is not
  checked, mark it `[verify]` and do not ship it as verified.
- Every bibliography entry should be cited; every citation key should resolve.
  Remove uncited entries or mark them as further reading deliberately.
- Quotes and paraphrases must be accurate; page/section references help.
- Check the chosen format (`report/references.bib` BibTeX, or Hayagriva if
  adopted) is supported by the pinned Typst version `[verify]`.

Useful checks:

```bash
# List citation keys used in source, then compare with the bibliography.
grep -RIn --include='*.typ' '#cite' report slides
# Look for unresolved/missing warnings after a clean compile.
grep -iE 'warning|error|unknown|missing|citation' "$tmp"/*.log
```

The grep is a guard, not a substitute for reading the compiled bibliography.

## Figures and tables

- Generate figures from stored result artifacts with a committed script. Record
  the input file/hash and the command.
- Prefer vector output (SVG/PDF) for line plots and diagrams; use sufficient
  resolution for raster images.
- Use consistent fonts, sizes, colors, axis labels, units, and significant
  digits across figures.
- Use colorblind-safe palettes and do not encode meaning by color alone.
- Captions are self-contained: what is plotted, dataset/split, metric,
  aggregation (mean/median), error bars/CI, seeds, and sample size.
- Label axes and include units. Do not truncate axes misleadingly; state log
  scales.
- Do not use screenshots of tables or console output when a real table/figure
  is possible.
- Reference every figure/table in the text; number them consistently via
  Typst labels.
- Generated tables must state the experiment ID or artifact path in the source
  or appendix.
- Check for clipping, missing glyphs, overlapping labels, and unreadable small
  text in the compiled PDF.

## Report and slides hygiene

Report:

- Structure: title/abstract, introduction, related work, method, experiments,
  results, discussion/limitations, reproducibility, Lean verification, refs,
  appendix.
- Method section states the exact objective, parameters, and what was
  verified vs assumed. `[verify]` paper details are resolved or disclosed.
- Results state dataset/split, metric, aggregation, seeds, and baseline.
- Limitations include phase/magnitude assumptions, mask artifacts, dataset
  scope, and floating-point vs Lean proof boundary.
- The Lean section says what is proved, over which exact model, and what is not
  claimed about the implementation.

Slides:

- Use the pinned slide package and a page size/theme fixed in the source.
- One message per slide; keep text readable at projection size.
- Every number on a slide matches the report/artifact. Slides may simplify,
  but must not introduce new unsupported claims.
- Include a limitations slide and a reproducibility/Lean status slide where
  relevant.
- Check timing/page limits and that no slide overflows or is cut off.
- Speaker notes, if used, are not a place to hide unverified claims.

## Submission checklist

- Clean compile of report and slides from the repository root.
- No unresolved warnings, missing references, or missing images.
- Bibliography keys and DOIs checked; no fabricated entries.
- Figures traceable to scripts/artifacts; captions complete.
- Report and slides agree with the experiment registry and raw results.
- Lean claims match the trust table in `proofs/README.md` (or
  `proofs/TRUST.md`) and `docs/lean-verification.md`; no "formally verified
  implementation" wording unless the trust boundary supports it.
- PDFs generated at `report/main.pdf` / `slides/slides.pdf` or in release
  artifacts, not accidentally committed.
- Page/size limits and course naming requirements met.
- Read the extracted text or PDF once end-to-end for broken layout and typos.

## Outputs

- Compilable report and slide sources.
- Clean PDFs at `report/main.pdf` and `slides/slides.pdf` (or release
  artifacts), ignored by git.
- Bibliography with resolved citations.
- Figures generated from recorded artifacts, with captions.
- A compile log/check record for the delivery commit.

## Definition of done

- Report and slides compile from a clean checkout with the pinned Typst version.
- All report and slide prose is English; `make english` passes.
- No unexplained warnings; all citations, labels, and image paths resolve.
- Every figure/table is reproducible or has a documented manual source.
- Report and slides are numerically consistent with the result artifacts.
- Generated PDFs are not committed unless the delivery policy explicitly says
  so.
- Submission limits (pages, size, naming) are checked.
- Any remaining `[verify]` or `TBD` item is visible and assigned, not silently
  presented as final.
