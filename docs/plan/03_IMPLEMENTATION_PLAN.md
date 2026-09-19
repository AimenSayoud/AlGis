# ALGER-3D — Repository Implementation Plan · v1.0

> How the repository described in `01_PROJECT_PLAN.md` (what & why),
> `02_PIPELINE_EXECUTION.md` (how) and `04_TICKET_AND_NOTES_SYSTEM.md` (project management)
> is actually built, in what order, and what "done" means at each step.
>
> This document covers **construction of the repository**, not the research phases P0–P11.
> The research phases are tracked as tickets in `_ledger/`.

---

## 1. Starting point

The repository contained three planning documents and a one-line `.gitignore`. No code,
no environment, no tests, no project-management substrate. Every technical decision has
already been made on paper; none of it was executable.

The goal of this work package is therefore narrow and concrete:

> **Turn the three plans into a working, tested, reproducible repository skeleton in which
> phases P1–P11 can be executed without further architectural decisions.**

---

## 2. Design principles for the build

| # | Principle | Consequence |
|---|---|---|
| B1 | **Logic in the package, orchestration in notebooks** | Everything testable lives in `src/alger3d/`; notebooks only call it. |
| B2 | **Offline-testable core** | Every pure function (geometry, statistics, datum maths, decomposition) has a synthetic test that runs with no network and no credentials. |
| B3 | **Network at the edges** | Modules that touch GEE/ASF/Mapillary/Earthdata expose thin, injectable clients so the rest of the code stays testable. |
| B4 | **Fail loudly on silent errors** | CRS mismatches, missing geoid grids, mixed datums and out-of-range heights raise, never warn. |
| B5 | **Notebooks stored as text** | jupytext percent-format `.py` is the committed source of truth; `.ipynb` is a build artefact. Zero notebook diff noise. |
| B6 | **No hand-typed numbers** | All reported values pass through `metrics_registry.json`; `make check` enforces it. |
| B7 | **Config over constants** | No magic numbers in code; everything tunable lives in `config/config.yaml` and is read through `load_config()`. |
| B8 | **Small, reviewable modules** | One responsibility per module; public API re-exported from `alger3d/__init__.py`. |
| B9 | **Licence hygiene is structural** | `_open` vs `_research` variants are a first-class concept in `config` and `export`, not a convention people remember. |
| B10 | **The ledger is code** | Tickets are linted (schema, DAG, reciprocity) in CI; the board is rendered, never generated into git. |

---

## 3. Target layout (what gets created)

```
AlGis/
├── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE  NOTES.md  _BOARD.md
├── Makefile  pyproject.toml  environment.yml  .pre-commit-config.yaml  .gitignore
├── .github/workflows/ci.yml
├── config/
│   ├── config.yaml  secrets.example.env
│   ├── cars/README.md        # P10 configs land here
│   └── mintpy/README.md      # P9 templates land here
├── src/alger3d/              # 18 modules — see §4
├── tests/                    # synthetic, offline, deterministic — see §5
├── notebooks/*.py            # jupytext percent format, 14 phase notebooks
├── scripts/
│   ├── ledger.py  run_notebook.sh  check_registry_sync.py  bootstrap_dirs.py
├── templates/report.md.j2
├── _ledger/*.md              # atomic tickets (12-field schema)
├── context_bundles/*.json    # token-economical agent context
├── data/                     # git-ignored except manifest/aoi/reference/registry
├── reports/{figures,runs}/
└── docs/{plan,decisions,archive}/ phase_log.md data_dictionary.md ATTRIBUTION.md
```

---

## 4. Package build order (`src/alger3d/`)

Built bottom-up so every layer is testable before the next depends on it.

| Order | Module | Responsibility | Depends on |
|---|---|---|---|
| 1 | `config.py` | `Config` mapping with `root`, dotted `get()`, `path()`, variant resolution | — |
| 2 | `logging_utils.py` | phase logger, `write_run_metadata` (git sha, package versions, timestamp) | config |
| 3 | `registry.py` | metrics registry: `put`, `put_table`, `load`, `get`, dotted keys, atomic write | config |
| 4 | `manifest.py` | SHA-256, `register()`, `verify()` of `data/manifest.csv` | config |
| 5 | `crs.py` | CRS constants, `assert_crs`, `to_work`, `ell_to_egm08` / `egm08_to_ell`, grid check | — |
| 6 | `qa.py` | assertion helpers (`assert_range`, `assert_unique`, `assert_covers`, `QAReport`) | — |
| 7 | `raster.py` | open/clip/reproject, `write_cog`, `sample_points` (bilinear), `resample_match` | crs |
| 8 | `aoi.py` | load AOI/districts, buffer, bbox, district assignment | config, crs |
| 9 | `terrain.py` | `boundary_z`, `base_attributes`, `slope_aspect`, basement flag | raster |
| 10 | `morphometrics.py` | `compactness`, `shared_wall_and_gap`, `hw_ratio`, merged-block flag | — |
| 11 | `heights.py` | `robust_core`, `zonal`, `absolute_roof_raster`, `clip_height`, `ensemble`, `render_height_maplibre` | terrain |
| 12 | `validation.py` | `metrics`, `bootstrap_ci`, `metrics_table`, `calibration`, `split_reference` | — |
| 13 | `diagnostics.py` | RQ1 error models (OLS bias + quantile |error|), predictor frame, partial dependence | validation |
| 14 | `insar.py` | `los_unit_vectors`, `decompose_up_east`, σ propagation, significance flag | — |
| 15 | `icesat2.py` | granule search, photon filtering, roof/ground extraction (network at edge) | crs, raster |
| 16 | `streetlevel.py` | Mapillary / Panoramax / KartaView / Commons queries, review-sheet builder | config |
| 17 | `export.py` | GeoJSON/PMTiles/CityJSON/glTF export, `_open` vs `_research` variant gate | config |
| 18 | `viz.py` | figure helpers with a single house style, saved under `reports/figures/<phase>/` | config |

**Definition of done per module:** type hints, units in every docstring, no bare `except`,
`ruff` clean, and at least one test that would fail if the maths were wrong.

---

## 5. Test strategy

All tests are synthetic and hermetic — no network, no credentials, no downloaded data.

| Test file | What it proves |
|---|---|
| `test_config.py` | root discovery, dotted access, path building, variant switching |
| `test_registry.py` | round-trip, dotted keys, table writes, atomic overwrite |
| `test_manifest.py` | checksum stability, row round-trip, tamper detection |
| `test_crs.py` | CRS guards; EGM2008 grid presence is *reported*, conversion is skipped-with-reason if PROJ lacks the grid (never silently wrong) |
| `test_terrain.py` | boundary quantile on a known 25 % slope; `z_base` = downhill edge; `ground_range` |
| `test_heights.py` | roof from `DTM + h` lands at the true roof; MapLibre `render_h` puts the roof back at `z_roof`; 10 m basement covers the downhill drop; erosion fallback |
| `test_morphometrics.py` | synthetic terrace row: `shared_wall_ratio` ≈ 1 on party walls, `w_gap` recovers a known 3 m alley |
| `test_validation.py` | metrics against hand-computed values; bootstrap CI brackets the point estimate; split is deterministic under seed |
| `test_insar_decompose.py` | known (v_up, v_east) → LOS → recovered, sign convention locked |
| `test_diagnostics.py` | error model recovers an injected slope-dependent bias |
| `test_ledger.py` | schema validation, cycle detection, reciprocity, ready-queue, NOTES line cap |

`pytest -q` must be green at every commit. CI runs it on Python 3.11 and 3.12.

---

## 6. Project-management substrate

Implemented exactly as specified in `04_TICKET_AND_NOTES_SYSTEM.md`, with four corrections
found while reading it:

| Issue in the blueprint | Fix applied |
|---|---|
| `detect_cycles` constructs `Ticket("", "", "", "", 0, "", "")` — 7 positional args for an 8-field dataclass; raises `TypeError` on any dangling dependency | dependency lookup uses `tickets.get(node)` with a `None` guard; no dummy construction |
| `cmd_ready` sorts by `priority` as a string → alphabetical (`critical < high < low < medium`) | explicit priority rank map, `critical > high > medium > low` |
| Reciprocity (`dependencies` ↔ `blocks`) is described but never checked | `lint` asserts it, with `--fix` to repair |
| `parse_yaml_frontmatter` mishandles quoted strings containing `:` and unquoted lists | frontmatter parsed with PyYAML when available, strict fallback parser otherwise |

Added beyond the blueprint: `ledger.py new` (scaffold a ticket from the schema),
`ledger.py stats`, `ledger.py canvas` (writes `_WORKFLOW.canvas`), and `--json` output on
every command for agent consumption.

**Initial ticket set:** one ticket per phase deliverable derived from
`01_PROJECT_PLAN.md` §9 and the gates in §11 — seeded so `ledger.py ready` immediately
shows real work, with dependencies mirroring the pipeline DAG.

---

## 7. Execution order

1. **Foundation** — layout, packaging, env, lint config, licence, README, `.gitignore`.
2. **Package** — modules 1–18 in the order of §4.
3. **Tests** — written alongside each module; suite green before moving on.
4. **Ledger** — CLI, tickets, bundles, `NOTES.md`, `_BOARD.md`.
5. **Automation** — `Makefile`, `run_notebook.sh`, `check_registry_sync.py`, CI.
6. **Docs** — ADR-0001…0006, phase log, data dictionary, attribution.
7. **Notebooks** — 14 jupytext sources wired to the package API.
8. **Verification** — `make check` from a clean tree; commit; push.

---

## 8. Acceptance criteria for this work package

- [ ] `pytest -q` green, no skips other than the documented EGM2008-grid skip.
- [ ] `ruff check .` and `ruff format --check .` clean.
- [ ] `python3 scripts/ledger.py lint` — schema valid, DAG acyclic, reciprocity holds.
- [ ] `python3 scripts/ledger.py notes-check` — `NOTES.md` under 200 lines.
- [ ] `python3 scripts/check_registry_sync.py` — report renders, no hand-typed numbers.
- [ ] `make check` runs all of the above in one command and exits 0.
- [ ] Every notebook source imports cleanly (`python -m compileall notebooks`).
- [ ] `README.md` gets a new contributor from clone to green tests in under five commands.

---

## 9. Explicitly out of scope here

Running the research phases. No data is downloaded, no credentials are used, no cloud job is
submitted. The notebooks are wired and importable but the phases themselves are executed by
the owner once accounts (GEE, CDSE, NASA Earthdata, Mapillary) exist — that is ticket
`S-001` onwards, not this work package.
