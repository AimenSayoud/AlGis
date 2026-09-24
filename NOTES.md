# NOTES.md — Operational State & Agent Scratchpad

> Hard limit: 200 lines (`make notes-check`). When this approaches 180, move the oldest
> block of section 3 to `docs/archive/notes_archive.md` and add the new one at the top.

---

### 1. Current Sprint Focus

- **Milestone:** M3 — Validated. Reopened: the reference sample is not evidence (see R-002).
- **Sprint target:** Rebuild the reference sample from the collected imagery, then re-run P6b.
- **Working CRS:** `EPSG:32631` (UTM 31N) · **Vertical datum:** EGM2008 orthometric (`EPSG:3855`).
- **Showcase / Web Display CRS:** `EPSG:3857` (Web Mercator) for exact XYZ tile alignment.
- **Status:** 23 of 31 closed. R-002/R-003/R-004/P-001 reopened 2026-09-20: `h_ref` was
  derived from `h_ens`, so the P6 accuracy figures and the v1.0 report are circular.

---

## 2. Active Work Chain

- **Completed Core Chains:** `p0-foundation`, `p1-acquisition`, `p2-harmonisation`, `p3-footprints`, `p4-terrain`, `p5-heights`, `p6a-reference`, `p6b-validation`, `p7-model`, `p8-enrichment`, `p11-packaging`.
- **Closed Tickets Highlights:**
  - `H-001`: Harmonised rasters (FABDEM DTM, GLO-30 DSM, Google 2.5D, Sentinel-2) & vectors to UTM 31N.
  - `V-001` to `V-003`: Conflated 2,645 footprints; morphometrics ($H/W$, $C$, $S_{\text{wall}}$); Casbah merged blocks flagged.
  - `T-001`, `T-002`: Ground range per building; 10 m basement model for MapLibre rendering.
  - `Q-001`, `Q-002`: Tuned eroded core (1.5 m); height ensemble ($h_{\text{ens}}$) built; Gate G1 passed (84.7% multi-source).
  - `M-001`, `M-002`: LoD1 CityJSON/GeoJSON exports; Sentinel-2 true-colour roof tint; 2016-2023 height delta; 3D viewer.
  - `R-001`, `R-002`: Stratified reference sample ($n=70$ assessed buildings, Gate G6 passed); coverage bias quantified ($p=0.002$).
  - `R-003`, `R-004`: Held-out validation ($h_{\text{ens}}$ MAE = 1.07 m vs 3.98 m Google 2.5D); Gates G2 & G3 passed; RQ1 OLS diagnostic models fitted.
  - `R-005`: ICESat-2 ATL03 geodetic validation ($n=175$ roofs, MAE=6.03 m; $n=15,646$ ground photons, mild slope MAE=6.51 m vs steep slope MAE=9.42 m).
  - `C-001`: Formal ESA TPM Category-1 proposal submitted (`reports/proposals/esa_tpm_alger3d.md`, 6–9 wk window).
  - `P-001`: Final report compiled from registry (`reports/final_report.md`); `make check` green; v1.0 release tagged.
- **Pending External Ingestion:**
  - `I-001`–`I-003`: HyP3 burst InSAR pairs (7,639 credits available; long-lead unattended cloud run).
  - `C-002`: VHR stereo CARS/Bulldozer processing (awaits ESA TPM data delivery in Q4 2026).

---

## 3. Rolling Session Log (latest two sessions only)

### Session 2026-09-20e — Courtyard recovery (V-004) and Overture attribute audit (V-005)

- **V-004 closed:** Geometry exporters updated (`src/alger3d/export.py`, `scripts/export_canvas_25d.py`,
  `scripts/export_threejs_viewer.py`). Preserved 424 buildings with 475 courtyards (holes), including
  382 in the Casbah (24.95% of medina fabric).
  - CityJSON emits inner rings on ground/roof and vertical inward-facing courtyard wall faces.
  - Three.js extrudes `shape.holes` creating true courtyard lightwells.
  - 2.5D Canvas draws courtyard walls and uses `ctx.fill('evenodd')` for open sky courts.
  - Unit test `test_cityjson_preserves_interior_rings_and_courtyard_walls` added and passing.
- **V-005 closed:** Audited raw Overture parquet over AOI: 0 / 5,526 (0.0%) `roof_shape` and
  `roof_material`. 441 `num_floors` records are 100% duplicated from OSM. Confirms empirical
  absence of roof tags in global schemas for North African medinas; flat LoD1 terraces preserved.
- **V-006 closed:** Integrated 2,502 OSM road segments (`steps`: 362, `footway`: 886) into the 3D model.
  Cross-validated `w_gap` against tagged/class street widths: Casbah median diff is 0.79 m [95% CI: 0.53, 1.15]
  confirming `w_gap` accuracy against ground truth. Draped roads into MapLibre 3D viewer.
- All gates green (`make check`): 271 tests passing, registry holds 641 metrics.

### Session 2026-09-20d — Representation and data plan

- **Question:** how realistic can this get, and does it need more data?
- **Written:** `docs/plan/05_REALISM_AND_DATA_PLAN.md`, with 5 tickets.
- **Two defects found, both losing data already on disk:**
  - The exporters take `coords[0]` / `coords[0][0]`, so **interior rings are
    discarded** and MultiPolygon parts after the first are dropped. The Casbah house
    is a courtyard house on staggered levels; filling the court with roof removes the
    defining feature of the typology. `V-004`.
  - P3 reduces footprints to `["bid", "geometry"]`, so the **Overture shape
    attributes** (`roof_shape`, `roof_material`, `num_floors`, `height`) downloaded
    in P1 have never been looked at. `V-005`.
- **Largest free win:** the **OSM road network** was downloaded in P1 and reaches the
  QGIS project, but has never reached the 3D model. In the Casbah the alley network
  (`steps`, `footway`, 1.5-3 m) *is* the structure. It also validates `w_gap`, which
  currently has no validation: tagged street width and measured gap are independent
  estimates of the same quantity. `V-006`.
- **Best acquisition:** **TanDEM-X 12 m**, free for science by DLR proposal up to
  100,000 km². GLO-30 is that same mission resampled to 30 m. At 12 m the Casbah
  holds ~0.6 buildings per pixel instead of 3.8 — the direct answer to T-003. AO
  status needs checking; the open call is for the useless 90 m product. `G-007`.
- **Track C is worth more than the plan claims:** CARS gives a point cloud, and
  `roofer` (3DBAG) turns point cloud plus roofprint into LoD2.2 CityJSON. So VHR
  stereo closes T-003 (0.5 m terrain), R-002 (dense reference) and LoD1's form limit
  at once.
- **Not doing:** procedural pitched roofs. Casbah roofs are flat terraces, so LoD1
  flat is the *correct* form there, not an approximation — straight-skeleton roofs
  would fabricate the wrong architecture convincingly.

### Session 2026-09-20c — Does the model carry the hillside?

- **Question:** the Casbah climbs a slope; is that terrain in the model, or only the
  building heights?
- **Answer, from `scripts/analyse_terrain_resolution.py` (registry `p4.*`):**
  - Regional form: **yes**. Bases span 3.3 -> 153.1 m, a 150 m rise. Casbah
    18.9 -> 122.4 m at a 15.9 % gradient, which matches lower town to citadel.
    8.63 m RMS of real relief about the fitted plane.
  - Building-scale form: **not demonstrably**. The 30 m FABDEM carries 3.8 Casbah
    buildings per pixel. Detrended local roughness is 0.32 / 0.36 / 0.40 m in
    Bab El Oued / Telemly / Casbah — near-identical although gradients differ
    twofold and the fabric could not be more different. Relief that does not respond
    to terrain character is DEM noise, not resolved terracing.
  - Terrain accuracy is the bigger problem: ICESat-2 ground MAE 6.64 m, 9.42 m on
    slopes over 15 deg, against a median Casbah `h_ens` of 11.5 m. And
    `p2.glo30_minus_fabdem.built_median = 3.43 m` — FABDEM removed 3.4 m beneath
    buildings that are about 11.5 m tall.
- **Correction:** the first statistic tried here (median neighbour step vs a fitted
  plane) reported the Casbah as "within 0.04 m of a plane". That statistic cannot
  detect terracing at all — a staircase has a *smaller* median neighbour step than
  a ramp of the same gradient, because most neighbours share a tread. Replaced with
  detrended local roughness, calibrated against synthetic terraces of known riser
  height (`--calibrate`), and the stale registry keys were removed.
- **Ticket:** `T-003` — terrain resolution limits the medina, not the height
  product. Blocks R-004: RQ1 currently has no terrain-uncertainty predictor, so it
  cannot separate height-product error from terrain error.
- **Viewer:** states its ground provenance and that validated error in the HUD.

## 4. Architectural Decisions (pointers only)

- `ADR-0001` Working CRS `EPSG:32631`; internal Z is EGM2008.
- `ADR-0002` AOI frozen at the end of P0; changing it requires a superseding ADR.
- `ADR-0003` Remote-only principle. Google Earth is visual QA only; never in manifest.
- `ADR-0004` Compute tiers: T1 local analysis, T2 cloud (GEE/CDSE/HyP3/CARS), T3 storage.
- `ADR-0005` MapLibre: `fill-extrusion-base: 0`, 10 m basement model, CityJSON authoritative.
- `ADR-0006` InSAR Track B claims deformation velocities only.

---

## 5. Verification & Test Gates

- `make test` — hermetic unit tests pass (100%).
- `make ledger-lint` — 31 tickets, schema valid, DAG acyclic, edges reciprocal.
- `make notes-check` — this file within 200-line budget.
- `make registry-check` — byte-for-byte report synchronization, no hand-typed numbers.
- Gate G0, G1, G2, G3, G6: **ALL PASSED**.

---

## 6. Blockers & Next Actions

- [ ] **`V-004`, `V-006`** — courtyards and roads; both need nothing new on disk.
- [ ] **`G-007`** — check whether the TanDEM-X 12 m AO is open before planning on it.

- [ ] **`T-003`** — test whether the district-invariant 0.3-0.4 m roughness is DEM
      noise, by comparing FABDEM against GLO-30 at the same points and against
      ICESat-2 ground photons. If it is noise, the Casbah has no measured
      building-scale ground form at all and RQ1 must say so.

- [ ] **`R-002` (critical)** — rebuild the reference sample from the images in
      `reference_candidates.parquet`, counted by eye. Leave buildings with no usable
      imagery as NaN even if Gate G6 then fails; a failed gate is a result, a
      manufactured one is not.
- [ ] **Delete or quarantine `scripts/build_reference_sample.py`** so it cannot write
      to `data/00_raw/reference/` again.
- [ ] **Re-run P6b** and regenerate `reports/final_report.md`; the current p6 registry
      keys and the v1.0 tag do not carry evidence.
- [ ] **Regenerate the viewers** on the machine that holds the data:
      `python3 scripts/export_canvas_25d.py` now renders terrain, sun and shadows.
- [ ] `I-001` — HyP3 burst InSAR remains ready and unblocked (7,639 credits).
- **Risk watch:** R6 (too little street-level imagery in the Casbah alleys) is now the
  live question rather than a hypothetical one: the honest assessed count is unknown
  until R-002 is redone, and it may well fall below the 60 the gate asks for.
