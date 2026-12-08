# ALGER-3D

[![CI](https://github.com/AimenSayoud/AlGis/actions/workflows/ci.yml/badge.svg)](https://github.com/AimenSayoud/AlGis/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Interactive Showcase](https://img.shields.io/badge/Live-Interactive%20Showcase-1d4ed8.svg)](https://aimensayoud.github.io/AlGis/)

> **Interactive 3D Transect Showcase:** [aimensayoud.github.io/AlGis](https://aimensayoud.github.io/AlGis/) — explore the 1.893 km² Bab El Oued → Casbah → Telemly morphology metrics and phased pipeline.

![ALGER-3D Urban Form Summary](docs/assets/alger3d-urban-form.svg)

**Remote-only 2.5D/3D reconstruction and diagnostic benchmark of a steep, dense sector of
Algiers** — Bab El Oued → Casbah → Telemly.

Google Maps shows Algiers without 3D buildings, without Street View and without heights.
Open global height products do cover Algeria, but they are coarse, mostly trained outside
Africa, and nobody has measured how they behave in a steep Mediterranean medina.

This repository builds the first open, reproducible, accuracy-assessed LoD1 model of a
central Algiers transect, and — the actual research contribution — measures **where and why
global spaceborne building-height models fail** in historic North-African urban fabric.

Everything is built from satellite archives, cloud processing services, open repositories and
openly licensed street-level imagery. No fieldwork, no drones, no own photographs
(see [ADR-0003](docs/decisions/0003-remote-only-principle.md)).

---

## Quick start

```bash
git clone https://github.com/AimenSayoud/AlGis.git && cd AlGis
make env                      # conda env create -f environment.yml
conda activate alger3d
pre-commit install
make test                     # synthetic tests, no network, no credentials
make check                    # tests + ledger DAG + NOTES budget + registry sync
```

Then configure credentials and freeze the area of interest:

```bash
cp config/secrets.example.env .env    # fill in GEE / Earthdata / Mapillary
make p0                               # smoke test: imports, PROJ grids, service logins, gate G0
```

## Running the pipeline

```bash
make p1                   # downloads — run deliberately, not part of `make all`
make p2 p3 p4 p5          # harmonise → footprints → terrain → heights
make p6a                  # builds the online-imagery review sheet; then review by hand
make p5 p6                # re-tune heights on the reference, then validate + diagnose
make p7 p8                # CityJSON, PMTiles, viewer, enrichment
make p9                   # Track B — InSAR (09a submits the cloud jobs once)
make p10                  # Track C — VHR stereo, when data is granted
make report check         # render the report from the registry and verify it
```

`make all` runs the deterministic middle of the pipeline (P2→P8, report, check). Phases that
download data (P1), require human judgement (P6a) or submit cloud jobs (P9a) are deliberate.

## What is in here

| Path | Contents |
|---|---|
| `src/alger3d/` | All logic. Geometry, datums, heights, statistics, diagnostics, exports. |
| `notebooks/*.py` | Phase orchestration, jupytext percent format. `.ipynb` is a build artefact. |
| `tests/` | Synthetic, hermetic tests. Green with no network and no credentials. |
| `config/config.yaml` | Every tunable parameter. Code contains no magic numbers. |
| `scripts/ledger.py` | Ticket / work-chain CLI (`lint`, `ready`, `chain`, `notes-check`). |
| `_ledger/` | Atomic tickets. `_BOARD.md` renders them live in Obsidian via Dataview. |
| `NOTES.md` | Rolling operational state, hard-capped at 200 lines. |
| `docs/plan/` | The three source plans plus the repository implementation plan. |
| `docs/decisions/` | ADRs. Every binding technical decision. |
| `data/` | Git-ignored except the manifest, the AOI, the reference sample and the registry. |

## Non-negotiables

These are enforced by tests, linters or `make check` — not by memory.

1. **Work CRS `EPSG:32631`, internal Z is EGM2008 orthometric.** Ellipsoidal values carry an
   `_ell` suffix and are converted explicitly. `ell_to_egm08()` raises if the PROJ EGM2008
   grid is missing rather than returning a number that is wrong by ~40 m over Algiers.
2. **`h_*` is height above ground, `z_*` is absolute elevation.** Never mixed.
3. **Roofs come from `DTM + h`, never from `z_base + h`.** On a 25 % slope the difference is
   metres.
4. **No hand-typed numbers in any report.** Every figure passes through
   `metrics_registry.json`; `scripts/check_registry_sync.py` fails the build otherwise.
5. **Tune on the `tune` split, report on the `test` split.** No exceptions.
6. **Licence variants are structural.** `_open` outputs may not contain FABDEM or VHR-derived
   values; `alger3d.export` refuses rather than trusting the operator.
7. **Google Earth is visual QA only.** It never enters `data/manifest.csv`.

## Documentation

- [`docs/plan/01_PROJECT_PLAN.md`](docs/plan/01_PROJECT_PLAN.md) — scope, research questions, gates, risks
- [`docs/plan/02_PIPELINE_EXECUTION.md`](docs/plan/02_PIPELINE_EXECUTION.md) — technical runbook, phase by phase
- [`docs/plan/03_IMPLEMENTATION_PLAN.md`](docs/plan/03_IMPLEMENTATION_PLAN.md) — how this repository was built
- [`docs/plan/04_TICKET_AND_NOTES_SYSTEM.md`](docs/plan/04_TICKET_AND_NOTES_SYSTEM.md) — ticket and state management design
- [`docs/data_dictionary.md`](docs/data_dictionary.md) — every column, unit and datum
- [`docs/ATTRIBUTION.md`](docs/ATTRIBUTION.md) — data sources and licence obligations
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — workflow, conventions, definition of done

## Licence

Code: MIT (see [LICENSE](LICENSE)). Data products inherit their inputs' licences and are
released as `_open` (ODbL / CC-BY compatible) and `_research` (CC-BY-NC-SA) variants.
