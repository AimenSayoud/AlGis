# Notebooks

These `.py` files are **jupytext percent-format** sources — the committed source of
truth. The `.ipynb` is a build artefact and is git-ignored, so notebook diffs never carry
output blobs, execution counts or metadata churn.

```bash
jupytext --to notebook 05_heights_ensemble.py   # open it in Jupyter
make p5                                          # or execute it headlessly
```

`scripts/run_notebook.sh` converts, runs with papermill, and archives the executed copy
under `reports/runs/<phase>_<timestamp>.ipynb`.

## Structure

Every notebook follows the same six sections, in order:

1. **Parameters** — tagged `parameters` for papermill; loads the config and writes run metadata.
2. **Load** — read inputs from their declared paths.
3. **Process** — call `alger3d`. No analysis logic is defined in a notebook.
4. **QA** — a `QAReport` that fails the phase rather than printing a warning.
5. **Save** — write outputs to the paths in `config/config.yaml`.
6. **Registry & figures** — every reported number to the metrics registry; figures to
   `reports/figures/<phase>/`.

## Rules

- **No logic here.** If it deserves a test, it belongs in `src/alger3d/`.
- **No manual steps.** Cloud jobs are submitted *and polled* in code. The single human
  step in the whole pipeline is the storey review in `06a`, which is a judgement, not a wait.
- **No hand-typed numbers.** Anything quoted anywhere goes through `registry.put`.
- **Runs top to bottom from a clean kernel**, or the phase is not done.
