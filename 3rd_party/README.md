# Third-party references

This directory records the third-party projects, reference implementations, and
tools used to build and cross-check the singing-voice-separation work. It does
**not** contain copied source code.

## Policy

1. **Pinned Python dependencies** are declared in `pyproject.toml` and resolved
   by `uv.lock`. `MANIFEST.toml` records their licence and role.
2. **Reference implementations** are cloned at a pinned commit into
   `3rd_party/vendor/<slug>/`, which is Git-ignored. They are never imported by
   the project package and never redistributed.
3. **External artefacts** that cannot be safely redistributed (MATLAB research
   code, the source paper's unavailable implementation) are documented only.
4. No model weights, datasets, or non-commercial binaries are committed.
5. No third-party source enters the build path without a licence entry in
   `MANIFEST.toml`.

## Layout

```text
3rd_party/
├── MANIFEST.toml              # provenance, licence, role, and pin for each entry
├── README.md                  # this file
├── LICENSES/                  # verbatim upstream licence texts
│   ├── museval-MIT.txt
│   ├── musdb-MIT.txt
│   ├── stempeg-MIT.txt
│   ├── mir-eval-MIT.txt
│   ├── librosa-ISC.txt
│   ├── gammatone-BSD-3-Clause.txt
│   └── robust-pca-MIT.txt
├── notices/
│   └── THIRD_PARTY_NOTICES.md # attribution summary
├── fetch_third_party.py       # clone pinned reference revisions
└── vendor/                    # ignored; created by the fetch script
```

## What is tracked

| Entry | Kind | Role | Licence |
|---|---|---|---|
| museval 0.4.1 | PyPI | BSSEval v4 metrics | MIT |
| musdb 0.4.3 | PyPI | MUSDB18 parsing | MIT |
| stempeg 0.2.6 | PyPI | STEMS decoding | MIT |
| mir_eval 0.8.2 | PyPI | reference metrics | MIT |
| librosa 1.0.1 | PyPI | audio I/O, STFT, pYIN | ISC |
| gammatone 1.0.3 | PyPI (reference) | filterbank oracle | BSD-3-Clause |
| rpca 0.1.6 | PyPI (reference) | independent PCP cross-check | MIT |
| nussl (reference clone) | reference | Huang 2012 IALM/masks | MIT |
| posenhuang-rpca | external | canonical MATLAB RPCA/SVS | MIT |
| Open-Unmix | external | deep 4-stem baseline | MIT code; umx/umxhq |
| Demucs | external | deep 4-stem baseline | MIT code |
| dganguli/robust-pca | reference clone | independent PCP/ADMM | MIT |
| WNNM reference code | external | equation reference | no clear grant |
| Li, Hu & Wang (2023) | external | source method, no code | article CC BY 4.0 |

## Install

```bash
make install-mss          # museval, musdb, stempeg
make install-thirdparty   # mss + gammatone reference
```

Or directly:

```bash
uv sync --locked --extra mss --extra reference
```

## Fetch reference implementations

```bash
make third-party-fetch
```

This clones each `kind = "reference"` entry at the exact commit recorded in
`MANIFEST.toml` into `3rd_party/vendor/`. Existing checkouts are verified
against the pinned revision and left alone if they match. The directory is
ignored by Git.

## Check the manifest

```bash
make third-party-check
```

The check validates required fields, unique slugs, licence-file existence, and
that every `pypi` entry appears in `pyproject.toml`.

## Running reference code

Reference code is not on `sys.path`. Run it explicitly, for example:

```bash
PYTHONPATH=3rd_party/vendor/robust-pca python -c "from r_pca import RobustPCA"
```

Record the exact commit and command in `docs/third-party-runs.md`. Do not import
reference code from `src/voice_separation/`; if a stable adapter is ever needed,
it belongs in `src/voice_separation/third_party/` with a contract test.

## Licence handling

Each PyPI entry keeps the exact upstream licence text under `LICENSES/`.
Redistribution flags are `false` because the project depends on the packages but
does not bundle them. The `robust-pca` reference is MIT; even so, its source is
not committed here. WNNM and the 2023 method are not vendorable: the former has
no clear redistribution grant, and the latter has no public code.

This is engineering provenance, not legal advice. Review before publishing a
source or binary bundle that includes third-party material.
