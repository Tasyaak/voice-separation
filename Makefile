.PHONY: help install test lint english plan lean report slides clean

help:
	@printf '%s\n' \
	  'make install  Create .venv and install package + dev dependencies' \
	  'make test     Run tests' \
	  'make lint     Run Ruff' \
	  'make english  Reject Cyrillic prose in human-facing files' \
	  'make plan     Regenerate planning/gantt.md and planning/kanban.md' \
	  'make lean     Build Lean proofs and run sorry/axiom audit' \
	  'make report   Compile report/main.typ to report/main.pdf' \
	  'make slides   Compile slides/slides.typ to slides/slides.pdf' \
	  'make clean    Remove generated planning and Typst outputs'

install:
	uv venv
	uv pip install -e '.[audio,metrics,plots,dev]'

test:
	uv run pytest

lint:
	uv run ruff check .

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

clean:
	rm -f report/main.pdf slides/slides.pdf
	rm -f planning/gantt.md planning/kanban.md
