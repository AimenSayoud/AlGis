# NOTES.md — Operational State & Agent Scratchpad

> Hard limit: 200 lines (`make notes-check`). When this approaches 180, move the oldest
> block of section 3 to `docs/archive/notes_archive.md` and add the new one at the top.

---

### 1. Current Sprint Focus

- **Milestone:** M2 — Harmonised Reference Grid & Footprint Regularisation.
- **Sprint target:** Close `H-001` (P2 raster/vector harmonisation), launch `I-001` (HyP3 InSAR).
- **Working CRS:** `EPSG:32631` (UTM 31N) · **Vertical datum:** EGM2008 orthometric.
- **Status:** P0 (Foundation) and P1 (Acquisition) 100% complete; 10 tickets closed (32%).

---

## 2. Active Work Chain

- **Chain:** `p2-harmonisation` — ticket `H-001` (bundle `context_bundles/p2-harmonisation.json`)
- **Queue:**
  - [x] `S-001` Create accounts and store credentials — **DONE** (2026-09-19)
  - [x] `S-002` Draw and freeze the AOI — **DONE** (2026-09-19)
  - [x] `S-003` Smoke-test the environment and service logins — **DONE** (2026-09-19)
  - [x] `S-004` Gate G0 — confirm source coverage — **DONE** (2026-09-19)
  - [x] `G-001` Download Overture footprints (5,526 buildings) — **DONE** (2026-09-19)
  - [x] `G-002` Download Google Open Buildings 2.5D (2016, 2019, 2023) — **DONE** (2026-09-19)
  - [x] `G-003` Download terrain models (GLO-30 and FABDEM) — **DONE** (2026-09-19)
  - [x] `G-004` Download OSM buildings, levels and streets — **DONE** (2026-09-19)
  - [x] `G-005` Build Sentinel-2 summer composite — **DONE** (2026-09-19)
  - [x] `G-006` Download ICESat-2 ATL03/ATL08 granules (91 files) — **DONE** (2026-09-19)
  - [ ] `H-001` Harmonise rasters and vectors to UTM 31N and EGM2008 — **READY**, high
- Long-lead parallel tracks ready:
  - [ ] `I-001` Submit HyP3 burst interferograms (ASF) — **READY**, medium
  - [ ] `C-001` Submit ESA Third Party Missions proposal — **READY**, high

---

## 3. Rolling Session Log (latest two sessions only)

### Session 2026-09-19 — P0 Verification & P1 Remote Data Acquisition

- **Focus:** Complete Earth Engine authentication, verify Gate G0, acquire all primary datasets.
- **Accomplishments:**
  - Diagnosed QGIS canvas issue: generated native `EPSG:3857` commune polygons, GeoPackage `gis/AlGis_Boundaries.gpkg` and turnkey project `gis/AlGis_3857_Ready.qgs`.
  - Executed `notebooks/00_setup_smoke_test.py`: 100% cells passed, Gate G0 passed (73,370 valid Google 2.5D height pixels).
  - Executed `notebooks/01_acquire_data.py`:
    - 5,526 Overture building footprints downloaded.
    - Google Open Buildings 2.5D downloaded for 2016, 2019, 2023 at 1 m.
    - GLO-30 DSM (36.9 MB) and FABDEM DTM (41.4 MB) verified and registered.
    - OSM buildings (4,377) and levels (441) downloaded via multi-endpoint Overpass.
    - Sentinel-2 cloud-masked summer median composite written to COG.
    - 91 ICESat-2 ATL03/ATL08 granules downloaded and checksummed via `earthaccess`.
    - `data/manifest.csv` updated with 100 verified entries (SHA-256). All QA passed 3/3.
  - Resolved `rioxarray` top-level registration in `src/alger3d/raster.py`.
- **Status:** Closed tickets `S-001` to `S-004` and `G-001` to `G-006`. Ready for `H-001` (P2).

---

## 4. Architectural Decisions (pointers only)

- `ADR-0001` Working CRS `EPSG:32631`; internal Z is EGM2008.
- `ADR-0002` AOI frozen at the end of P0; changing it requires a superseding ADR.
- `ADR-0003` Remote-only principle. Google Earth is visual QA only; never in manifest.
- `ADR-0004` Compute tiers: T1 local analysis, T2 cloud (GEE/CDSE/HyP3/CARS), T3 storage.
- `ADR-0005` MapLibre: `fill-extrusion-base: 0`, 10 m basement model, CityJSON authoritative.
- `ADR-0006` InSAR Track B claims deformation velocities only.

---

## 5. Verification & Test Gates

- `make test` — hermetic unit tests pass.
- `make ledger-lint` — 31 tickets, schema valid, DAG acyclic, edges reciprocal.
- `make notes-check` — this file within 200-line budget.
- Gate G0: **PASSED** (73,370 pixels).
- Phase P1 QA: **3/3 PASSED** (0 missing raw files, 0 modified raw files, ICESat-2 granules confirmed).

---

## 6. Blockers & Next Actions

- [ ] Execute `notebooks/02_harmonise_grid.py` (`H-001` — Phase P2).
- [ ] Submit ASF HyP3 InSAR pairs via `notebooks/09a_insar_hyp3_submit.py` (`I-001`).
- [ ] Draft ESA TPM proposal (`C-001`).
