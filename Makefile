# ALGER-3D — one entry point for everything.
#
#   make env && conda activate alger3d
#   make check          # tests, lint, ledger DAG, NOTES budget, registry sync
#   make p2 p3 p4 p5    # run phases
#
# Phases that download data (p1), need human judgement (p6a) or submit cloud jobs (p9a)
# are deliberately excluded from `make all`.

SHELL     := /bin/bash
MAMBA_PY  := $(wildcard $(HOME)/.micromamba/envs/alger3d/bin/python)
PY        ?= $(if $(MAMBA_PY),$(MAMBA_PY),python3)
NB        := notebooks
RUN       := scripts/run_notebook.sh
LEDGER    := $(PY) scripts/ledger.py

.DEFAULT_GOAL := help

# ---------------------------------------------------------------- environment
.PHONY: env dirs install
env: ## create or update the conda environment
	conda env create -f environment.yml || conda env update -f environment.yml --prune

install: ## install the package in editable mode into the active environment
	$(PY) -m pip install -e ".[geo,stats,dev]"

dirs: ## recreate the git-ignored data and report directories
	$(PY) scripts/bootstrap_dirs.py

# ---------------------------------------------------------------- quality
.PHONY: test test-all lint format check ledger-lint notes-check registry-check
# Always `$(PY) -m pytest`, never the bare entry point: a `pytest` on PATH can belong
# to a different interpreter than the one holding the environment.
test: ## run the hermetic test suite (no network, no credentials)
	$(PY) -m pytest -q -m "not network and not credentials"

test-all: ## run every test, including those needing network or credentials
	$(PY) -m pytest -q

lint: ## ruff check and format --check
	$(PY) -m ruff check .
	$(PY) -m ruff format --check .

format: ## apply ruff fixes and formatting
	$(PY) -m ruff check --fix .
	$(PY) -m ruff format .

ledger-lint: ## ticket schema, DAG acyclicity and dependency reciprocity
	$(LEDGER) lint

notes-check: ## fail if NOTES.md exceeds its 200-line budget
	$(LEDGER) notes-check

registry-check: ## fail on hand-typed numbers or a stale report
	$(PY) scripts/check_registry_sync.py

check: test lint ledger-lint notes-check registry-check ## everything the CI runs
	@echo ""
	@echo "All gates passed: tests, lint, ticket DAG, notes budget, registry sync."

# ---------------------------------------------------------------- ledger
.PHONY: ready stats canvas chain ticket
ready: ## tickets whose dependencies are all closed
	$(LEDGER) ready

stats: ## ticket counts by status, milestone, discipline and chain
	$(LEDGER) stats

canvas: ## regenerate _WORKFLOW.canvas from the dependency graph
	$(LEDGER) canvas

chain: ## inspect a work chain: make chain CHAIN=p5-heights
	@if [ -z "$(CHAIN)" ]; then echo "usage: make chain CHAIN=<name>"; exit 1; fi
	$(LEDGER) chain $(CHAIN)

ticket: ## scaffold a ticket: make ticket ID=T-042 TITLE="Do the thing"
	@if [ -z "$(ID)" ] || [ -z "$(TITLE)" ]; then \
		echo 'usage: make ticket ID=T-042 TITLE="Do the thing" [DISCIPLINE=terrain] [CHAIN=p4-terrain]'; exit 1; fi
	$(LEDGER) new $(ID) "$(TITLE)" --discipline "$(or $(DISCIPLINE),general)" --chain "$(or $(CHAIN),default)"

# ---------------------------------------------------------------- phases
.PHONY: p0 p1 p2 p3 p4 p5 p6a p6 p7 p8 p9a p9 p10 report all
p0:  ## P0 setup, AOI freeze, service smoke test, gate G0
	$(RUN) $(NB)/00_setup_smoke_test.py
p1:  ## P1 acquisition — downloads, run deliberately
	$(RUN) $(NB)/01_acquire_data.py
p2:  ## P2 harmonisation to UTM 31N and EGM2008
	$(RUN) $(NB)/02_harmonise.py
p3:  ## P3 footprints and morphometrics
	$(RUN) $(NB)/03_footprints_morphometrics.py
p4:  ## P4 terrain base, ground range, basement flag
	$(RUN) $(NB)/04_terrain_base.py
p5:  ## P5 per-source heights and ensemble (gate G1)
	$(RUN) $(NB)/05_heights_ensemble.py
p6a: ## P6a build the online imagery review sheet — human review follows
	$(RUN) $(NB)/06a_reference_online.py
p6:  ## P6b validation and RQ1 diagnostics (gates G2, G3)
	$(RUN) $(NB)/06b_validation_diagnostics.py
p7:  ## P7 CityJSON, PMTiles, terrain tiles, viewer
	$(RUN) $(NB)/07_model_export_viewer.py
p8:  ## P8 roof tint, hillshade, 2016-2023 change layer
	$(RUN) $(NB)/08_enrichment_temporal.py
p9a: ## P9a submit HyP3 burst interferogram jobs — run once
	$(RUN) $(NB)/09a_insar_hyp3_submit.py
p9:  ## P9b MintPy time series and up/east decomposition (gate G5)
	$(RUN) $(NB)/09b_insar_mintpy_decompose.py
p10: ## P10 VHR stereo, dense reference, diagnostics re-run (gate G4)
	$(RUN) $(NB)/10_vhr_stereo.py

report: ## render reports/final_report.md from the metrics registry
	$(PY) scripts/check_registry_sync.py --write

all: p2 p3 p4 p5 p6 p7 p8 report check ## the deterministic middle of the pipeline

# ---------------------------------------------------------------- housekeeping
.PHONY: clean clean-runs help
clean: ## remove caches and build artefacts
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache .ruff_cache build dist src/*.egg-info
	find notebooks -name '*.ipynb' -delete

clean-runs: ## remove executed notebooks and run metadata
	rm -rf reports/runs/*.ipynb reports/runs/*.json

help: ## list every target
	@echo "ALGER-3D — available targets:"
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'
