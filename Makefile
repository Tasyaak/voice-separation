.PHONY: help install install-core install-audio install-evaluation install-dev install-mss install-thirdparty lock-check versions test lint english plan lean report slides data-fetch data-extract third-party-fetch third-party-check clean

help:
	@printf '%s\n' \
	  'make install             Install every locked Python extra' \
	  'make install-core        Install only the base numerical/audio-I/O packages' \
	  'make install-audio       Install base + librosa' \
	  'make install-evaluation  Install base + audio, metrics, and plots' \
	  'make install-dev         Install base + pytest and Ruff' \
	  'make install-mss         Install museval, musdb, and stempeg' \
	  'make install-thirdparty  Install the mss extra plus gammatone reference' \
	  'make lock-check          Verify pyproject.toml and uv.lock agree' \
	  'make versions            Show Python, package, and tool versions' \
	  'make test                Run tests with the locked dev extra' \
	  'make lint                Run Ruff with the locked dev extra' \
	  'make english             Reject Cyrillic prose in human-facing files' \
	  'make plan                Regenerate planning/gantt.md and planning/kanban.md' \
	  'make lean                Build Lean proofs and run sorry/axiom audit' \
	  'make report              Compile report/main.typ to report/main.pdf' \
	  'make slides              Compile slides/slides.typ to slides/slides.pdf' \
	  'make data-fetch          Download LFS dataset archives into data/raw/' \
	  'make data-extract        Extract data/raw archives into data/extracted/' \
	  'make third-party-fetch   Clone pinned reference implementations (ignored)' \
	  'make third-party-check   Validate 3rd_party/MANIFEST.toml' \
	  'make clean               Remove generated planning and Typst outputs'

install:
	uv sync --all-extras --locked

install-core:
	uv sync --locked

install-audio:
	uv sync --locked --extra audio

install-evaluation:
	uv sync --locked --extra audio --extra metrics --extra plots

install-dev:
	uv sync --locked --extra dev

install-mss:
	uv sync --locked --extra mss

install-thirdparty:
	uv sync --locked --extra mss --extra reference

lock-check:
	uv lock --check

versions:
	uv run --locked --all-extras python scripts/show_versions.py

test:
	uv run --locked --all-extras pytest

lint:
	uv run --locked --all-extras ruff check .

english:
	./scripts/check_english.py

plan:
	python scripts/render_plan.py

lean:
	./scripts/check_lean.sh

report:
	typst compile --font-path report/fonts report/main.typ report/main.pdf

slides:
	typst compile --root . --font-path slides/fonts slides/slides.typ slides/slides.pdf

data-fetch:
	git lfs pull

# Extracted audio is deliberately untracked; see docs/datasets.md.
data-extract:
	mkdir -p data/extracted/MUSDB18-7-STEMS data/extracted/DSD100subset
	unzip -q -o data/raw/MUSDB18-7-STEMS.zip -d data/extracted/MUSDB18-7-STEMS
	unzip -q -o data/raw/DSD100subset-2024-06-02.zip -d data/extracted/DSD100subset

third-party-fetch:
	./3rd_party/fetch_third_party.py

third-party-check:
	python -m unittest tests.test_third_party_manifest

clean:
	rm -f report/main.pdf slides/slides.pdf
	rm -f planning/gantt.md planning/kanban.md
