# NOTES.md — Operational State & Agent Scratchpad

> Hard limit: 200 lines (`make notes-check`). When this approaches 180, move the oldest
> block of section 3 to `docs/archive/notes_archive.md` and add the new one at the top.

---

## 1. Current Sprint Focus

- **Milestone:** M1 — Raw Data. Accounts, a frozen AOI, every input downloaded and registered.
- **Sprint target:** close `S-001` (accounts) and `S-002` (freeze the AOI), then open P1.
- **Working CRS:** `EPSG:32631` (UTM 31N) · **Vertical datum:** EGM2008 orthometric.
- **Status:** repository scaffold complete; no data acquired yet, by design.

---

## 2. Active Work Chain

- **Chain:** `p0-foundation` — bundle `context_bundles/p0-foundation.json`
- **Queue:**
  - [ ] `S-001` Create accounts and store credentials — **READY**, critical
  - [ ] `S-002` Draw and freeze the AOI — blocked on `S-001`
  - [ ] `S-003` Smoke-test the environment and service logins — blocked on `S-001`
  - [ ] `S-004` Gate G0 — confirm source coverage — blocked on `S-002`, `S-003`
- Next chain once M1 opens: `p1-acquisition` (6 tickets, parallel-safe with `p9-insar`).

---

## 3. Rolling Session Log (latest two sessions only)

### Session 2026-09-19 — repository construction

- **Focus:** turn the three planning documents into an executable repository.
- **Built:**
  - `src/alger3d/` — 18 modules: config, logging, registry, manifest, CRS/geoid, QA,
    raster, AOI, terrain, morphometrics, heights, validation, diagnostics, InSAR,
    ICESat-2, street-level, export, viz.
  - `tests/` — 194 hermetic tests, no network or credentials. 2 skips are the
    EGM2008-grid tests, which skip loudly rather than passing vacuously.
  - Ledger system: `scripts/ledger.py`, 31 tickets, 13 context bundles, `_BOARD.md`,
    `_WORKFLOW.canvas`.
  - `Makefile`, GitHub Actions CI, ADRs 0001-0006, notebook sources for P0-P11.
- **Corrections made to the plans while implementing them:**
  - `w_gap` measured by nearest-neighbour distance reads the terraced house next door,
    not the street. Replaced with an outward-normal ray cast, which recovers a known
    3 m alley exactly. (`tests/test_morphometrics.py`)
  - The blueprint's `detect_cycles` built a 7-argument `Ticket` for an 8-field
    dataclass and raised on any dangling dependency. Rewritten with a `None` guard.
  - The blueprint's ready-queue sorted priority strings alphabetically, ranking
    `critical` below `high`. Replaced with an explicit rank map.
  - Dependency reciprocity was specified but never checked. `lint` now asserts it,
    with `--fix`.
  - `mintpy_azimuth_to_heading` is `90 - azimuth`, not `180 - azimuth`; verified
    against the nominal Sentinel-1 headings in both geometries.
- **Status:** `make check` green. Nothing downloaded; that starts at `S-001`.

---

## 4. Architectural Decisions (pointers only)

- `ADR-0001` Working CRS `EPSG:32631`; internal Z is EGM2008. `*_ell` columns are
  ellipsoidal and convert explicitly; conversion raises if PROJ lacks the geoid grid.
- `ADR-0002` AOI frozen at the end of P0; changing it requires a superseding ADR.
- `ADR-0003` Remote-only. No fieldwork, no drones, no own photos, no institutional
  requests. Google Earth is visual QA and may never enter `data/manifest.csv`.
- `ADR-0004` Compute tiers: T1 local analysis, T2 cloud (GEE/CDSE/HyP3/CARS), T3 storage.
- `ADR-0005` MapLibre: `fill-extrusion-base: 0`, the renderer's own 10 m basement,
  `render_h = z_roof - z_ground_centroid`. CityJSON is authoritative.
- `ADR-0006` Track B claims deformation velocities only. C-band PS heights are a
  scatterer-position analysis, never a building height.

---

## 5. Verification & Test Gates

- `make test` — 194 passed, 2 skipped (EGM2008 grid absent in this environment).
- `make lint` — ruff check and format clean.
- `make ledger-lint` — 31 tickets, schema valid, DAG acyclic, edges reciprocal.
- `make notes-check` — this file within its budget.
- `make registry-check` — report template contains no hand-typed numbers.

---

## 6. Blockers & Next Actions

- [ ] **`S-001`** — create the GEE, CDSE, NASA Earthdata, ESA EO Sign-In and Mapillary
      accounts; fill `.env` from `config/secrets.example.env`. Everything waits on this.
- [ ] **Install the PROJ EGM2008 grid** (`conda install -c conda-forge proj-data`).
      Until then the two datum tests skip and no ICESat-2 work can run.
- [ ] **`S-002`** — draw and freeze the AOI, then write the coordinates into ADR-0002.
- [ ] **`C-001`** — start the ESA TPM proposal in week 2; the answer takes 6-9 weeks and
      gate G4 depends on it.
- **Risk watch:** R6 (too little street-level imagery in the Casbah alleys) is the one
  that can weaken the headline result. Measure coverage early in `R-001`, not at `R-002`.
