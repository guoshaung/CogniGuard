PYTHON ?= python3
PDFLATEX_BIN ?= pdflatex
export PYTHONDONTWRITEBYTECODE=1
.PHONY: preview rebuild tables charts cn replay check
preview:
	cd export && $(PDFLATEX_BIN) -interaction=nonstopmode -halt-on-error preview.tex
	cd export && $(PDFLATEX_BIN) -interaction=nonstopmode -halt-on-error preview.tex
tables:
	$(PYTHON) src/tables.py
charts:
	$(PYTHON) inputs/collect_joint.py
	$(PYTHON) src/figures.py
	$(PYTHON) src/plots.py
cn:
	$(PYTHON) src/figures.py --zh
	$(PYTHON) src/plots.py --zh
replay:
	$(PYTHON) replay/compose_fig_tight.py replay/raw export/CogniGuard_replay.png
rebuild:
	$(MAKE) tables charts
	$(MAKE) preview
check:
	$(PYTHON) src/check.py
