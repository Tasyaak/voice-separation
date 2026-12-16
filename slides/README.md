# Slides: Singing Voice Separation via Robust PCA

Typst slide deck for the Numerical Linear Algebra course project. The theme is
a re-skinned Skoltech "15 years" presentation template; the deck itself is a
starter skeleton with explicit `TODO` markers and no invented results.

Tested with **Typst 0.15.1**. Newer 0.15.x releases should work; older
releases may reject newer syntax.

## Files

| Path | Purpose |
| --- | --- |
| `slides.typ` | The editable deck: title, motivation, RPCA/IALM, weighted RPCA, randomized SVD, Lean 4 plan, experiments, metrics, team plan, risks, conclusion, references |
| `defense.typ` | Team defense deck for 17 December 2026: 9 slides, 6-minute talk, ends on Contributions. Figures in `assets/` come from `experiments/` and `scripts/plot_slide_spectrogram.py` |
| `skoltech-slides.typ` | Reusable slide theme and helper API (`title-slide`, `slide`, `two-column-slide`, `figure-slide`, `section-slide`, `backup-slide`, `formula`, `keybox`, ...) |
| `assets/` | Template brand assets: three logo variants, title background, campus photo. Add your own figures here |
| `fonts/` | Bundled Liberation Sans Regular / Bold / Italic / Bold Italic |
| `.gitignore` | Keeps generated PDFs and PNG renders out of the source tree |

The deck references the paper by Li et al. (2023), DOI
[10.3390/s23063015](https://doi.org/10.3390/s23063015), on the references
slide.

## Install Typst

You need the `typst` command on `PATH`. Check with:

```sh
typst --version
```

### Linux

Official release (works on any distribution):

1. Open <https://github.com/typst/typst/releases>.
2. Download the archive for your architecture, for example
   `typst-x86_64-unknown-linux-musl.tar.xz`.
3. Extract and install:

```sh
tar -xf typst-x86_64-unknown-linux-musl.tar.xz
sudo install -m 755 typst-x86_64-unknown-linux-musl/typst /usr/local/bin/typst
```

If you do not have `sudo`, install into your user prefix instead:

```sh
mkdir -p ~/.local/bin
install -m 755 typst-x86_64-unknown-linux-musl/typst ~/.local/bin/typst
# ensure ~/.local/bin is on PATH
```

Package managers:

```sh
# Arch
sudo pacman -S typst

# Fedora
sudo dnf install typst

# Debian / Ubuntu (availability depends on release)
sudo apt install typst

# Homebrew on Linux
brew install typst

# Cargo (any distribution with a Rust toolchain)
cargo install --locked typst-cli
```

### macOS

```sh
# Homebrew (recommended)
brew install typst

# MacPorts
sudo port install typst

# Cargo
cargo install --locked typst-cli
```

Alternatively download the `typst-aarch64-apple-darwin.tar.xz` or
`typst-x86_64-apple-darwin.tar.xz` archive from the official releases page,
extract it, and move `typst` to `/usr/local/bin`.

### Windows

```powershell
# winget
winget install Typst.Typst

# Scoop
scoop install typst

# Chocolatey
choco install typst
```

Or download the `typst-x86_64-pc-windows-msvc.zip` archive from the official
releases page, extract it, and add the folder containing `typst.exe` to
`PATH`.

### Nix / NixOS

Run without installing permanently:

```sh
nix shell nixpkgs#typst --command typst --version
```

Install into your profile:

```sh
nix profile install nixpkgs#typst
```

Inside a flake dev shell, add `pkgs.typst` to `buildInputs`; in a NixOS
configuration, add `pkgs.typst` to `environment.systemPackages`.

## Compile

Run all commands from this `slides/` directory, because `skoltech-slides.typ`
loads `assets/...` relative to itself.

```sh
cd slides
typst compile --font-path fonts slides.typ
```

The defense deck compiles the same way:

```sh
typst compile --font-path fonts defense.typ
```

This writes `slides.pdf` next to `slides.typ`. The PDF is a build artifact and
is ignored by `.gitignore`; do not commit it.

Write the PDF somewhere outside the tree instead:

```sh
typst compile --font-path fonts slides.typ /tmp/slides.pdf
```

From the repository root, keep the root explicit:

```sh
typst compile --root . --font-path slides/fonts slides/slides.typ /tmp/slides.pdf
```

### Live preview / watch

```sh
typst watch --font-path fonts slides.typ
```

`typst watch` recompiles the output whenever a source file changes. Open the
PDF in a viewer that refreshes automatically, or use `typst watch` together
with `typst-preview` if installed. Without `--font-path fonts`, the bundled
Liberation Sans is not found.

### PDF and image export

PDF export is the normal compile output:

```sh
typst compile --font-path fonts slides.typ slides.pdf
```

PNG export, one file per page:

```sh
typst compile --font-path fonts --format png --ppi 150 slides.typ 'slide-{p}.png'
```

Selected pages:

```sh
typst compile --font-path fonts --pages 1-3,7 slides.typ /tmp/selected.pdf
```

Font discovery check:

```sh
typst fonts --font-path fonts | grep -i "liberation sans"
```

## Fonts

The original Skoltech theme uses Arial, which is proprietary. This deck ships
**Liberation Sans**, a metric-compatible free replacement, in `fonts/`. The
theme font stack is:

```typst
#let font-sans = ("Liberation Sans", "TeX Gyre Heros")
```

`--font-path fonts` (or `TYPST_FONT_PATHS=fonts`) is required. Without it,
Typst reports `unknown font family: liberation sans`.

Do not add `"Arial"` to the font stack unless Arial is actually installed on
the machine; Typst will otherwise warn about an unknown family.

Liberation Sans includes Cyrillic coverage, so any Cyrillic text renders
without extra fonts. The current deck is fully in English.

## Template assets vs. content assets

These files are **template assets**, not project results:

- `assets/logo-15-blue.png` — title-slide logo
- `assets/logo-15-gray.png` — corner mark on white content slides
- `assets/logo-15-white.png` — corner mark on blue section slides
- `assets/bg-title.png` — title-slide background
- `assets/bg-campus.jpg` — optional full campus photo; currently unused
- `fonts/*.ttf` — bundled theme font

Students should keep or replace them deliberately:

- To use your own logo or background, replace the file with the same name and
  roughly the same aspect ratio, or edit the asset variables near the top of
  `skoltech-slides.typ` (`logo-blue`, `logo-gray`, `logo-white`, `bg-title`,
  `bg-campus`).
- To remove branding entirely, set the corresponding variable to `none` and
  adjust `_background()` / `title-slide()` in `skoltech-slides.typ`.
- Do not put experimental plots in place of logos. Add new figures as
  `assets/your-figure.png` and reference them with `figure-slide(...)` or a
  plain `#image("assets/your-figure.png", width: 70%)`.

No old-project result figures or generated PDFs are included.

## Deck editing notes

- Change project metadata in the `#show: skoltech-slides.with(...)` block in
  `slides.typ`: `project-short`, `project-long`, `course`, `affiliation`,
  `author`, `date`.
- Search for `TODO` and `#note[...]` to find every unfinished item. Replace
  placeholders with measured values only after the experiments exist.
- The Lean 4 slide is deliberately narrow. It states four exact scalar
  theorems for an integer model that are already proved in `proofs/`, and it
  marks matrix-level RPCA/SVD, SVT, and floating-point correctness as roadmap.
  Do not claim more than that; update the slide only when proofs and CI
  actually exist.
- Keep body text near 24 pt, titles at 42 pt, and formulas readable from the
  back of a room. Prefer cutting words over shrinking fonts.
- For long formulas, use the local `eq(...)` helper (31 pt) instead of
  `formula(...)` (40 pt).

## Troubleshooting

**`unknown font family: liberation sans`**
Pass `--font-path fonts`, or set `TYPST_FONT_PATHS=fonts`. Verify that
`fonts/LiberationSans-Regular.ttf` exists and that `typst fonts --font-path
fonts` lists it.

**`unknown font family: arial` / `tex gyre heros`**
A fallback font is not installed. Keep Liberation Sans first in the stack and
pass `--font-path fonts`; do not add Arial unless it is installed.

**`file not found` for `assets/...`**
Compile from `slides/`, or pass `--root` covering both `slides/` and the asset
paths. The asset paths in `skoltech-slides.typ` are relative to that file.

**PDF is stale or not refreshing**
Stop and restart `typst watch`. Check that the viewer is watching the same
output path, and confirm that the command's output file is writable.

**`typst: command not found`**
Reinstall using one of the methods above and confirm the install directory is
on `PATH` (`~/.local/bin`, `/usr/local/bin`, or the Nix profile).

**`error: unknown argument` or syntax errors after an upgrade**
Check `typst --version`. The deck was tested on 0.15.1. If you are on a much
older or newer release, install 0.15.1 or adapt the syntax and recompile.

**Math or Cyrillic glyphs show as boxes**
Use the bundled Liberation Sans via `--font-path fonts`. If you replace the
font family, choose one with Cyrillic coverage.

**No network access**
The deck imports no Typst packages and does not download anything at compile
time. Only the local `skoltech-slides.typ`, `assets/`, and `fonts/` are used.

## Clean build check

```sh
cd slides
typst compile --font-path fonts slides.typ /tmp/slides.pdf
rm -f /tmp/slides.pdf
```

A successful build exits with status 0 and prints nothing. Do not commit
`slides.pdf` or `slide-*.png`.
