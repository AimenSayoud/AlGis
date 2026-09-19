# ALGER-3D — Project Plan (Planification) · v0.2

> Remote-only, code-first 2.5D/3D reconstruction of a steep, dense sector of Algiers
> (Bab El Oued → Casbah → Telemly), built and validated exclusively from satellite data,
> online services, open repositories and published algorithms.
>
> Companion file: `02_PIPELINE_EXECUTION.md` (how exactly: repo, notebooks, code, commands).

---

## 0. Document control

| Field | Value |
|---|---|
| Project code | `alger3d` |
| Owner | Aymen |
| Version | **v0.2** — remote-only reframing + external review integrated |
| Previous | v0.1 (archived in `docs/archive/`) |
| Update rule | Change of scope, AOI, source, metric or gate → new version + ADR in `docs/decisions/` |

### 0.1 Changes from v0.1

| Change | Reason |
|---|---|
| **Remote-only principle** (§1.1): no fieldwork, no own photos, no drones, no contact with Algerian institutions | Owner's constraint |
| Validation rebuilt on online street-level imagery + ICESat-2 + VHR-stereo reference | Field reference sample no longer possible |
| Track C (VHR stereo) promoted from optional to **core for the research result** | Only route to a dense, unbiased height reference remotely |
| Track B refocused on **deformation (v_up, v_east)**; PS building height demoted to exploratory | C-band double-bounce: dominant scatterers sit at wall–ground corners |
| RQ1 reframed as a **diagnostic benchmark** (error vs slope, canyon H/W, compactness, size) | Turn the expected medina failure into the main finding |
| Compute tiers T1/T2/T3 declared per phase; cloud services (GEE, CDSE, ASF HyP3) preferred | No heavy local SAR/stereo processing |
| Metrics registry: no hand-typed numbers in any report | Docs-as-code, avoid drift |
| Footprint erosion as a tuned parameter; MapLibre basement check | Review items, corrected where the review was wrong (see ADR-0005) |

---

## 1. Vision, principles and problem statement

Google Maps / Google Earth show Algiers without photorealistic 3D, without Street View and
without building heights. Open global height products cover Algeria, but they are coarse,
mostly trained outside Africa, and nobody has measured how they behave in a steep, very
dense Mediterranean medina.

**Vision:** the first open, reproducible, accuracy-assessed 3D building model of a central
Algiers transect, plus a diagnostic benchmark explaining *where and why* global spaceborne
building-height models fail in historic North-African urban fabric.

### 1.1 Remote-only principle (binding)

Everything is obtained from:
- satellite archives and processing services (Copernicus Data Space Ecosystem, Google Earth
  Engine, ASF / HyP3, NASA Earthdata, ESA Third Party Missions via online proposal);
- open datasets and repositories (Overture, OSM, GlobalBuildingAtlas, Google Open Buildings);
- online, openly licensed street-level/photo platforms (Mapillary, Panoramax, KartaView,
  Wikimedia Commons);
- published algorithms and open-source code.

Not used: drones, fieldwork, own photos, requests to Algerian bodies, Google imagery/3D as a
data source (Google Earth is allowed only for **visual QA**, never for creating data, per its
terms).

### 1.2 What "better than Google Maps" means (measurable)

1. Every building in the AOI has a height (Google: none).
2. Buildings sit correctly on the slopes (checked automatically and visually).
3. Every height has provenance and an uncertainty; errors are measured per district.
4. The model is open and reusable, with licences tracked per layer.
5. Extra layers: 2016–2023 change and ground/building deformation from Sentinel-1.

We do not try to beat Google's 2D photo texture with open data.

---

## 2. Research questions

| ID | Question | Phases |
|---|---|---|
| **RQ1** | **How and why do global spaceborne building-height products fail in a steep, dense North-African medina?** Error of Google Open Buildings 2.5D, GlobalBuildingAtlas, GLO-30 nDSM and OSM levels modelled as a function of **terrain slope, urban-canyon ratio H/W, footprint compactness, footprint size and merged-block status**, per district. | P5, P6 |
| RQ2 | Does a terrain-aware multi-source ensemble outperform the best single source, and is its uncertainty calibrated? | P5, P6 |
| RQ3 | What ground and building deformation (vertical and east–west) does Sentinel-1 reveal across the transect, and does it concentrate on slopes, coastal fill or specific building types? | P9 |
| RQ4 | How much does VHR stereo (CARS + Bulldozer) improve heights over open products, and how reliable is it as a remote reference? | P10 |

Headline framing for publication: *"Benchmarking the Global South: how topography and
vernacular urbanism break global spaceborne 3D building models — the case of Algiers."*

---

## 3. Scope

### 3.1 AOI

- One polygon of **~1–2 km²** covering three strata: **Bab El Oued** (colonial/modern, near
  sea level), **Casbah** (historic medina, contiguous houses, alleys 1.5–3 m, steep),
  **Telemly** (modern buildings on steep ground).
- Drawn remotely (QGIS / geojson.io over OSM + Sentinel-2), saved as
  `data/00_raw/aoi/aoi.geojson`; strata in `districts.geojson`.
- Processing buffer 300 m. **Frozen at the end of P0** (ADR-0002).

### 3.2 In scope

- LoD1 buildings with terrain-correct base; per-source heights; ensemble + uncertainty.
- Diagnostic benchmark (RQ1) with morphometric predictors computed from open vectors + DEM.
- Remote validation: online street-level imagery, ICESat-2, VHR-stereo reference.
- Web viewer (MapLibre) + authoritative CityJSON; optional Cesium/3D Tiles.
- Track B: Sentinel-1 deformation (ascending + descending, decomposed).
- Track C: VHR stereo DSM/DTM (data via ESA TPM proposal or Copernicus access if it covers
  Algiers).

### 3.3 Out of scope

- Fieldwork, drones, own photography, institutional requests in Algeria.
- Photorealistic texture, façades, interiors.
- Building height from C-band PS as a claim (exploratory only; see RQ3/P9).
- LoD2 beyond a small exploratory test in Track C.
- Commercial use of outputs that include NC-licensed inputs.

---

## 4. Deliverables

| ID | Deliverable | Format | Phase |
|---|---|---|---|
| D1 | Reproducible repository (code, notebooks, env, docs, tests, `make check`) | Git | P0→ |
| D2 | Data manifest (source, URL, version, licence, checksum) | `data/manifest.csv` | P1 |
| D3 | Conflated footprints + morphometrics + QA flags | GeoParquet | P3 |
| D4 | Terrain + per-building base, ground range, basement check | COG + GeoParquet | P4 |
| D5 | Per-building heights (all sources, ensemble, σ) | GeoParquet | P5 |
| D6 | Reference datasets (street-level, ICESat-2, VHR) with provenance | CSV/GeoParquet | P6, P10 |
| D7 | Diagnostic benchmark (error models, figures) + **metrics registry** | JSON + report | P6 |
| D8 | LoD1 model: CityJSON (authoritative), glTF, PMTiles, terrain tiles, viewer | files | P7–P8 |
| D9 | Deformation products (v_LOS asc/desc, v_up, v_east) linked to buildings | GeoParquet + COG | P9 |
| D10 | VHR DSM/DTM-derived heights (derived products only) | COG + GeoParquet | P10 |
| D11 | ESA TPM proposal (online submission) | PDF | parallel |
| D12 | Auto-generated report + paper draft | Markdown → LaTeX | P11 |

---

## 5. Success criteria

Targets are hypotheses; the measured value is the result.

| Criterion | Metric | Target |
|---|---|---|
| Completeness | % AOI footprints with ensemble height | ≥ 95 % |
| Reference size (street-level) | assessed buildings | ≥ 60 (of ~120 drawn) |
| Reference size (VHR, if Track C) | buildings with VHR height | ≥ 80 % of AOI |
| Accuracy – open model, non-Casbah | MAE vs VHR reference (or street-level if no VHR) | ≤ 4 m (to measure) |
| Accuracy – VHR vs street-level/ICESat-2 | MAE | ≤ 1.5 m |
| Diagnostics | Error model explains variance (e.g. R² or deviance explained) | reported with CIs |
| Uncertainty calibration | refs inside ±1σ | ~60–75 % |
| Terrain fit | buildings with downhill drop > 10 m (MapLibre basement exceeded) | listed; handled in CityJSON |
| Reproducibility | `make all` from raw data → identical registry | 100 % |
| Docs integrity | numbers in report not from registry | 0 (`make check`) |

Metrics always: bias, MAE, RMSE, NMAD, n, bootstrap 95 % CI, per district and source.

---

## 6. Data inventory and licences

Outputs inherit the most restrictive input licence. Two variants where needed:
`*_open` (no NC inputs) and `*_research` (may include FABDEM / TPM-derived).

| Layer | Source | Access (remote) | Licence | Role |
|---|---|---|---|---|
| Footprints | Overture `building` | `overturemaps` CLI | ODbL | Primary footprints (GERS id) |
| Footprints + heights | GlobalBuildingAtlas (TUM) | mediaTUM / HuggingFace | check at download | Height source, footprint comparison |
| Heights 2016–2023 | Google Open Buildings 2.5D Temporal | Earth Engine | CC-BY-4.0 + ODbL | Height source, change layer |
| DSM | Copernicus DEM GLO-30 | CDSE / AWS open data | Copernicus DEM licence | Terrain, open variant |
| DTM | FABDEM v1-0 | data.bris download | **CC-BY-NC-SA-4.0** | Terrain, research variant |
| Levels, streets | OpenStreetMap | Overpass / Geofabrik | ODbL | Height source (weak), street widths |
| Optical | Sentinel-2 L2A | CDSE (openEO / STAC) or Earth Search | Copernicus free | Roof tint, context, AOI drawing |
| Spaceborne LiDAR | ICESat-2 ATL03/ATL08 | NASA Earthdata (`earthaccess`) | NASA open | Validation |
| SAR | Sentinel-1 IW SLC bursts | ASF + **HyP3 on-demand InSAR**, or CDSE | Copernicus free | Track B |
| VHR stereo | Pléiades / Pléiades Neo | ESA TPM online proposal; check CDSE/Copernicus contributing-mission access for Algiers | provider T&C, no raw redistribution | Track C, dense reference |
| Street-level photos | Mapillary, Panoramax, KartaView | web/API | CC-BY-SA (Mapillary) / per platform | Storey counts |
| Geotagged photos | Wikimedia Commons | API | per image (CC) | Storey counts (secondary) |
| Visual QA only | Google Earth Pro | viewer | Google ToS | **Never** a data source |

Rules: raw data immutable; every raw file in the manifest with SHA-256; attribution in
`docs/ATTRIBUTION.md` and in the viewer; TPM imagery never leaves `00_raw/vhr/`.

---

## 7. Methodological principles

1. Working CRS `EPSG:32631`; storage `EPSG:4326`; tiles `EPSG:3857`.
2. Vertical: internal Z = **EGM2008 orthometric**; ellipsoidal values carry `_ell` and are
   converted explicitly (tested).
3. `h_*` = height above ground, `z_*` = absolute elevation. Never mixed.
4. Roof on slopes: `z_roof = quantile(DTM + h)` over the (eroded) footprint core;
   `z_base = low quantile of DTM along the boundary`; `h = z_roof − z_base`.
5. Renderer heights are derived at export: MapLibre places extrusions at terrain(centroid)
   and adds a 10 m basement when base = 0, so `render_h = z_roof − DTM(centroid)` with
   `fill-extrusion-base = 0`; buildings whose downhill drop exceeds 10 m are flagged.
   CityJSON (absolute `z_base`/`z_roof`) is the authoritative geometry.
6. No spline upsampling of 30 m DEMs as if they were fine terrain.
7. Provenance kept per source; ensemble never overwrites sources.
8. No tuning on evaluation data: parameters (erosion, presence threshold, weights) chosen by
   cross-validation or on a tuning split, reported on a held-out split.
9. **No hand-typed numbers**: every figure/table/number in reports comes from
   `metrics_registry.json` or generated tables.
10. Logic lives in the `alger3d` package; notebooks orchestrate; every notebook runs
    top-to-bottom without manual steps (cloud jobs are submitted **and polled** in code).

---

## 8. Compute topology

| Tier | Resources | Used for |
|---|---|---|
| **T1 Local** | Laptop, conda env `alger3d` | P0–P8 analysis, vectors, zonal stats, validation, viewer, tests |
| **T2 Cloud processing** | Earth Engine; CDSE (openEO / Sentinel Hub); ASF HyP3; Colab or a rented Linux VM / Docker for CARS + Bulldozer and MintPy if local is insufficient | P1 extractions, P9 interferograms, P10 stereo |
| **T3 Storage** | Local disk + cloud drive/bucket; Zenodo for release | Raw archives, SAR products, release |

Rule: anything needing Linux-only builds or > 16 GB RAM runs in T2 via a script with a
logged config; the notebook only submits, polls, downloads and analyses.

---

## 9. Work breakdown structure

| Phase | Name | Tier | Main output | Effort (d) |
|---|---|---|---|---|
| P0 | Setup, governance, AOI freeze, accounts | T1 | repo, env, AOI, ADRs | 2 |
| P1 | Data acquisition (all remote) + manifest | T1/T2 | `00_raw`, manifest | 3 |
| P2 | Harmonisation (CRS, datum, clip, checks) | T1 | `01_interim` | 2 |
| P3 | Footprints + morphometrics (H/W, compactness, merged blocks) | T1 | footprints table | 4 |
| P4 | Terrain + base + basement check | T1 | terrain attributes | 2 |
| P5 | Heights per source + erosion tuning + ensemble | T1 | heights table | 4 |
| P6a | Remote reference sample (street-level, Commons) | T1 | reference CSV | 5 |
| P6b | Validation + diagnostic benchmark + registry | T1 | metrics registry, figures | 5 |
| P7 | LoD1 model, CityJSON, PMTiles, viewer | T1 | model + viewer | 4 |
| P8 | Enrichment + temporal layer | T1 | styled viewer, change layer | 3 |
| P9 | Track B – Sentinel-1 deformation (HyP3 + MintPy) | T2→T1 | v_up, v_east per building | 8–12 |
| P10 | Track C – VHR stereo (CARS + Bulldozer) | T2→T1 | VHR heights, dense reference, re-run P6 | 8–10 |
| P11 | Packaging, auto-report, paper | T1 | release v1.0 | 5 |

### 9.1 Definition of Done (every phase)

- [ ] Notebook runs top-to-bottom from a clean kernel, no manual steps (cloud jobs polled).
- [ ] Outputs at declared paths; QA cell passes.
- [ ] Figures in `reports/figures/<phase>/`; numbers written to the registry, not typed.
- [ ] `make check` passes (tests + registry sync).
- [ ] Phase log entry; deviations in an ADR; tag `pX-done`.

---

## 10. Schedule (~8–10 h/week; order and gates fixed, calendar flexible)

| Week | Core | Parallel |
|---|---|---|
| W1 | P0 | Accounts: GEE (non-commercial Cloud project), CDSE, NASA Earthdata (also used by ASF/HyP3), ESA EO Sign-In |
| W2 | P1 | ESA TPM proposal draft; check CDSE for any VHR collection over Algiers |
| W3 | P2, P3 start | Proposal |
| W4 | P3 morphometrics | **Submit TPM proposal** |
| W5 | P4 | P9: burst search, HyP3 job submission (asc + desc) |
| W6–W7 | P5 + **G1** | HyP3 jobs run in cloud |
| W8 | P7 viewer v0 (**M2**) | MintPy time series |
| W9–W11 | P6a reference, P6b validation + diagnostics | P9 decomposition |
| W12 | **G2/G3**, ensemble v2, registry v1 (**M3**) | TPM answer expected (≈6–9 weeks) |
| W13 | P8 | P9 link to buildings (**M4**) |
| W14–W16 | buffer | P10 if data arrived |
| W17–W19 | P11 | P10 → re-run P6 with VHR reference |
| W20 | **Release v1.0 (M5)** | Paper draft |

---

## 11. Decision gates

| Gate | When | Test | Yes | No |
|---|---|---|---|---|
| G0 | end P0 | Google 2.5D and GBA return data for the AOI | continue | drop missing source, ADR |
| G1 | end P5 | ≥ 95 % buildings with ≥ 2 sources | continue | add fallbacks; inspect Casbah blocks |
| G2 | end P6 | Ensemble beats best single source on held-out refs | ensemble = main height | best source = main, ensemble experimental |
| G3 | end P6 | Casbah MAE > 2× non-Casbah MAE | **run full diagnostic model** (error vs slope, H/W, compactness, size, merged); block-level Casbah model; headline result | per-building model everywhere; diagnostics still reported |
| G4 | TPM answer | VHR data granted (or CDSE VHR available) | P10; VHR becomes dense reference; re-run P6 | diagnostics on street-level + ICESat-2 only, with wider CIs; watch CO3D access |
| G5 | P9 mid | Coherent points cover ≥ 30 % of buildings in both geometries | building-level deformation + decomposition | area-level deformation only |
| G6 | P6a | ≥ 60 street-level references assessed | continue | extend draw, lower claims, lean on VHR/ICESat-2 |

---

## 12. Remote validation strategy

1. **Street-level reference (P6a):** stratified random draw (~120 buildings); for each, the
   notebook queries Mapillary / Panoramax / KartaView / Commons for images within ~40 m and
   produces a review sheet with links. Storeys counted by eye from online images;
   `h_ref = storeys × storey height (+ tall ground floor, + parapet)`, with uncertainty.
   Buildings without usable imagery stay `NaN` (no convenience substitutes). Coverage bias
   (images concentrate on streets reachable by vehicles/walkers) is quantified and reported.
2. **ICESat-2:** high-confidence photons inside eroded footprints → roof elevations; nearby
   ground photons → DTM check on slopes. Converted to EGM2008.
3. **VHR stereo (P10):** dense reference over nearly all buildings, itself validated against
   the street-level sample and ICESat-2. Enables statistically sound diagnostics (RQ1).
4. **Cross-source consistency** maps for anomaly detection.
5. Splits: tuning split vs held-out split, fixed seed, recorded in the registry.

---

## 13. Risk register

| ID | Risk | P | I | Mitigation |
|---|---|---|---|---|
| R1 | Ellipsoid/geoid mix-up | M | H | `_ell` suffix, tested conversion, sanity vs GLO-30 |
| R2 | Casbah footprints merged | H | M | flag, block-level model, diagnostic variable |
| R3 | Global products poor in medina | H | M | It is RQ1's finding |
| R4 | NC licence leakage | M | M | `_open` vs `_research` variants |
| R5 | TPM rejected/late | M | **H** | Check CDSE VHR; CO3D access later; diagnostics with wider CIs |
| R6 | Too few online street-level images (esp. Casbah alleys) | **H** | H | Commons + multiple platforms, report coverage bias, VHR reference |
| R7 | HyP3 quota / processing limits | M | M | Burst-level jobs over AOI only; one geometry first |
| R8 | GEE download size limits | M | L | 1 m export (4 m effective), tiled download |
| R9 | Time overrun | H | M | M3 alone is publishable (RQ1–RQ2) |
| R10 | Licence terms of VHR publication | L | M | Only derived products; keep T&C in `docs/` |
| R11 | Notebook drift | M | H | package logic, jupytext, `make all`, registry |
| R12 | Google Earth used as data by mistake | L | M | Not in manifest; visual QA only, stated in ADR |

---

## 14. ESA Third Party Missions proposal (online, parallel)

1. **Title:** Remote benchmarking of spaceborne 3D building models in a steep historic medina
   (Algiers) using VHR stereo, InSAR and spaceborne LiDAR.
2. **Institution:** Poznań University of Life Sciences (ESA member state). No in-country
   partner required.
3. **Objectives:** RQ1–RQ4; the VHR DSM serves as dense reference for open products.
4. **Data:** Pléiades Neo (or Pléiades) tri-stereo archive over the AOI, respecting minimum
   order area; optional X-band SAR.
5. **Methods:** CARS + Bulldozer; ICESat-2 validation; open code.
6. **Outputs:** derived DSM/DTM statistics, heights, LoD1 model, paper; no raw redistribution.
7. **Timeline:** 12 months.

---

## 15. Governance and best practices

- Git: `main` runnable; branch per phase; tags `pX-done`, `v1.0`; commits prefixed `pX:`.
- Notebooks: jupytext pairing, nbstripout, `NN_topic.ipynb`, Parameters → Load → Process →
  QA → Save → Registry → Figures.
- Code: `src/alger3d`, ruff + pre-commit, pytest (synthetic slope test first), type hints,
  units in docstrings.
- **Makefile**: `make env`, `make test`, `make p1 … p11` (papermill/jupytext execution),
  `make report`, `make check` (tests + registry sync + no hand-typed numbers).
- Data layers: `00_raw` (immutable) → `01_interim` → `02_processed` → `03_outputs`;
  GeoParquet + COG.
- Docs: README, `phase_log.md`, ADRs, `data_dictionary.md`, `ATTRIBUTION.md`.
- Weekly 30-min review: schedule, risks, next goal.

Initial ADRs: 0001 working CRS/datum · 0002 AOI · 0003 remote-only principle ·
0004 compute tiers · 0005 MapLibre rendering model (base 0 + basement, not negative bases) ·
0006 Track B scope (deformation first).

---

## 16. Publication plan

- Paper 1 (possible without Track C, weaker CIs; stronger with it): RQ1 + RQ2 diagnostic
  benchmark.
- Paper 2 / extension: RQ3 deformation and RQ4 VHR comparison.
- Release: code MIT/Apache-2.0; data `_open` (ODbL/CC-BY compatible) and `_research`
  (CC-BY-NC-SA); Zenodo DOI; viewer link.

---

## 17. First week actions

1. Create repo per `02_PIPELINE_EXECUTION.md` §2; environment; `make test` green.
2. Draw and freeze `aoi.geojson` + `districts.geojson` (ADR-0002).
3. Accounts: GEE, CDSE, NASA Earthdata, ESA EO Sign-In; store tokens in `.env`.
4. Write ADR-0003 (remote-only) and ADR-0005 (MapLibre model).
5. Start `docs/phase_log.md`.
