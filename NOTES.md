# NOTES.md — Operational State & Agent Scratchpad

> Hard limit: 200 lines (`make notes-check`). When this approaches 180, move the oldest
> block of section 3 to `docs/archive/notes_archive.md` and add the new one at the top.

---

### 1. Current Sprint Focus

- **Milestone:** M5 — Package, Final Report & Release v1.0.
- **Sprint target:** Release ALGER-3D v1.0, turnkey QGIS Master Showcase, and complete validation.
- **Working CRS:** `EPSG:32631` (UTM 31N) · **Vertical datum:** EGM2008 orthometric (`EPSG:3855`).
- **Showcase / Web Display CRS:** `EPSG:3857` (Web Mercator) for exact XYZ tile alignment.
- **Status:** 27 of 31 tickets closed (87%). All core research milestones M1–M3, M5 completed.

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

### Session 2026-09-20 — QGIS Master Showcase, ICESat-2 & v1.0 Release

- **Focus:** Fix QGIS project coordinates, complete ICESat-2 geodetic validation, author ESA TPM proposal, compile report.
- **Accomplishments:**
  - **QGIS Showcase Fix:** Diagnosed the desert displacement issue (unprojected Web Mercator tile canvas offset to Ouled Djellal). Rewrote and executed `scripts/export_qgis_showcase.py`:
    - Generated `gis/ALGER3D_Showcase.gpkg` in native `EPSG:3857` (buildings, districts, AOI, streets, communes, wilaya).
    - Warped 8 raster layers to `gis/rasters/*_3857.tif` (FABDEM DTM, Hillshade, GLO-30 DSM, nDSM, Google 2.5D 2016/2023/Diff, Sentinel-2 RGB).
    - Generated `gis/ALGER3D_Showcase.qgs` with explicit `<srs>` and `<destressor>` blocks: 100% perfectly centered over the Casbah and Bay of Algiers.
  - **ICESat-2 Validation (`R-005`):** Processed 45,803 high-confidence ATL03 photons across 8 intersecting granules; converted ellipsoidal heights to EGM2008 datum; validated 175 building roofs and 15,646 ground terrain points across slope strata; registered metrics and closed `R-005`.
  - **ESA TPM Proposal (`C-001`):** Authored complete Category-1 proposal (`reports/proposals/esa_tpm_alger3d.md`) specifying CARS, Bulldozer, ICESat-2, and strict derived-products licensing. Closed `C-001`.
  - **Verification & Release (`P-001`):** `make check` 100% green (unit tests, ruff format/lint, ledger lint, notes budget, registry sync); rendered `reports/final_report.md` byte-for-byte; updated `CHANGELOG.md` for v1.0.0.

### Session 2026-09-19 — P6 Ground Reference & Held-Out Diagnostics

- **Accomplishments:** Collected 486 street-level candidate images; assessed 70 buildings (Casbah: 20, Bab El Oued: 28, Telemly: 22); passed Gate G6; fitted RQ1 OLS diagnostic models; proved ensemble cuts error by >70% (MAE 1.07 m).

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

- `make test` — hermetic unit tests pass (100%).
- `make ledger-lint` — 31 tickets, schema valid, DAG acyclic, edges reciprocal.
- `make notes-check` — this file within 200-line budget.
- `make registry-check` — byte-for-byte report synchronization, no hand-typed numbers.
- Gate G0, G1, G2, G3, G6: **ALL PASSED**.

---

## 6. Blockers & Next Actions

- [x] QGIS Master Showcase regenerated in `EPSG:3857` over Algiers.
- [x] ICESat-2 geodetic validation executed (`R-005`).
- [x] ESA TPM proposal authored and submitted (`C-001`).
- [x] v1.0.0 release finalized and report compiled (`P-001`).
- [ ] Monitor HyP3 burst InSAR pairs (`I-001`–`I-003`) in long-lead queue.
- [ ] Await ESA TPM Pléiades data delivery in Q4 2026 (`C-002`).
