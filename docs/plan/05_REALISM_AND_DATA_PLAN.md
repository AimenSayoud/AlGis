# ALGER-3D — Representation and Data Plan · v1.0

> How realistic can this model honestly get, what is already paid for and unused, and
> what genuinely needs new data. Written after the terrain audit in T-003.
>
> Companion files: `01_PROJECT_PLAN.md` (scope), `02_PIPELINE_EXECUTION.md` (runbook),
> `03_IMPLEMENTATION_PLAN.md` (how the repository was built).

---

## 0. The question

The model shows 2,544 buildings as flat prisms on a hillside. Three things are asked
of it: are the buildings represented realistically, are the roads there at all, and
is the mountain the Casbah is built into actually in the model?

The short answers are: partly, no, and the shape yes but the form no. This document
separates what can be fixed from data already on disk, what needs a small amount of
new data, and what needs the data the project is already waiting on.

---

## 1. What the data supports today

| Layer | Have | Used in the 3D model | Note |
|---|---|---|---|
| Footprints (Overture) | ✅ 2,645 | exterior ring only | interior rings and extra parts discarded — §2.1 |
| Overture attributes | ❓ downloaded, never inspected | no | schema carries `roof_shape`, `roof_material`, `num_floors` — §2.3 |
| Heights (Google 2.5D, GBA, nDSM, OSM) | ✅ | ✅ `h_ens` | GBA never downloaded, `h_gba` null throughout |
| Terrain (FABDEM 30 m, GLO-30 30 m) | ✅ | ✅ `z_base`, viewer surface | 3.8 Casbah buildings per pixel — §4.1 |
| **Roads (OSM `highway`)** | ✅ **downloaded, in the GeoPackage** | ❌ **absent** | the largest free win — §3.1 |
| Sentinel-2 composite | ✅ | roof tint only | ground between buildings is a flat colour — §3.2 |
| ICESat-2 | ✅ 91 granules | validation only | the only independent check on terrain |
| VHR stereo | ⏳ ESA TPM pending | — | gate G4, the real fix — §5 |

### 1.1 The hillside is in the model; its form is not

Established in T-003 and worth restating because it frames everything below:

* Building bases span **3.3 → 153.1 m**. The Casbah runs 18.9 → 122.4 m at a 15.9 %
  gradient, matching lower town to citadel. Buildings sit at their own base
  elevations. **The mountain is there.**
* But the 30 m DTM carries 3.8 Casbah buildings per pixel, its detrended local
  roughness is the same 0.32–0.40 m in all three districts despite gradients
  differing twofold, and ICESat-2 puts it at **6.64 m MAE** (9.42 m on slopes over
  15°) against a median building height of 11.5 m. **The form is not measured.**

---

## 2. Defects — data already paid for and thrown away

These are not enhancements. They are losses in code that can be fixed without
acquiring anything.

### 2.1 Courtyards are discarded

`scripts/export_canvas_25d.py` takes `exterior = coords[0]` for a Polygon and
`coords[0][0]` for a MultiPolygon. Interior rings are dropped, and for a
MultiPolygon every part after the first is dropped with them.

This matters more here than in most cities. The Casbah house is a **courtyard
house**: rooms on several staggered levels around a central open court, reached
indirectly from the alley. A merged Casbah block — and 6 % of Casbah footprints are
flagged `flag_merged_block` — is precisely the case where interior rings should
exist. Rendering them solid replaces the defining feature of the typology with
roof.

Fix: keep interior rings through the pipeline, render roofs with an even-odd fill,
and emit them as inner rings in the CityJSON ground and roof surfaces. Wall faces
should be generated for interior rings too — a courtyard has walls.

### 2.2 MultiPolygon parts are silently lost

Same two lines. A building stored as several parts keeps only its first. The count
of affected features is unknown because nothing logs it. Log it, then fix it.

### 2.3 Overture attributes were never looked at

P3 reduces the footprint layer to `buildings[["bid", "geometry"]]`. The Overture
buildings schema carries `height`, `num_floors`, `roof_shape`, `roof_material`,
`roof_height`, `facade_material` and `facade_color`, conflated from OSM, Esri,
Microsoft and Google Open Buildings.

Coverage over Algiers is probably thin, and `num_floors` where present likely comes
from the same OSM tags that already feed `h_osm`, so it is not an independent
source. But `roof_shape` would be new information, and checking costs one query
against a file already on disk:

```bash
python3 - <<'PY'
import geopandas as gpd
g = gpd.read_parquet("data/00_raw/overture/buildings.parquet")
print(sorted(g.columns))
for c in ("height", "num_floors", "roof_shape", "roof_material", "facade_material"):
    if c in g.columns:
        print(f"{c:16} {g[c].notna().sum():5} / {len(g)} non-null")
PY
```

If `roof_shape` has meaningful coverage it feeds §3.3 directly. If it is empty, that
is a one-line finding for the paper: Overture's shape attributes do not reach a North
African medina.

---

## 3. Realism from data already on disk

Ranked by impact per unit of work.

### 3.1 Roads — the largest missing element

The OSM street network was downloaded in P1, is parsed by
`scripts/export_qgis_showcase.py` into an `osm_streets` layer, and appears in the
QGIS project. **It has never reached the 3D model.**

In most cities roads are context. In the Casbah they are the subject. The quarter's
structure *is* its alley network: `highway=steps`, `footway` and `pedestrian` ways
1.5–3 m wide, which is exactly the `w_gap` the morphometrics already measure. A
render showing the buildings without the alleys between them omits the thing that
makes the medina a medina.

Implementation, in order of cost:

1. **Drape centrelines on the terrain.** Sample `z` from the DTM along each way,
   draw as a line. Cheap, and immediately legible.
2. **Widen to ribbons by class.** CityGML 3.0 represents transportation from LoD1 as
   (multi)surfaces, decomposing into `TrafficArea` and `AuxiliaryTrafficArea` only at
   LoD2+. LoD1 surfaces are the right target here. Width from the `highway` tag where
   `width` is absent: motorway/primary ≈ 12 m, secondary ≈ 9 m, residential ≈ 6 m,
   service ≈ 4 m, pedestrian/footway ≈ 3 m, steps ≈ 1.5 m. Record the table in the
   data dictionary as an assumption, not a measurement.
3. **Cross-check against `w_gap`.** The measured building-to-building gap and the
   tagged street width are independent estimates of the same thing. Where they
   disagree badly, one of them is wrong — and that comparison is a publishable
   validation of `w_gap`, which currently has none.

Point 3 turns a rendering improvement into a research result. It is the strongest
single item in this document.

### 3.2 Ground surface from Sentinel-2

The ground between buildings is one flat colour. The Sentinel-2 summer composite is
already harmonised in `data/01_interim/s2_composite.tif` and already supplies
`roof_hex`. Sampling it outside footprints gives the open ground its real tone —
the harbour, the boulevards, the vegetated slopes above Telemly — at 10 m, which is
appropriate for a surface nobody is measuring.

### 3.3 Roof form, only where it is known

The Casbah's roofs are **flat terraces**, on staggered levels, connected across the
quarter into a continuous upper surface that historically functioned as a parallel
street network. LoD1 flat prisms are therefore the *correct* form there, not an
approximation. That is worth stating plainly in the paper: the usual LoD1 criticism
does not apply to this fabric.

Bab El Oued is colonial and modern, and does carry pitched tile roofs.
`bpypolyskel` computes hipped and gable roofs from a footprint via the straight
skeleton, and such approaches generate LoD2.1 from 2D footprints and imagery alone.

**Do not apply it blind.** Straight-skeleton roofs over the Casbah would fabricate
an architecture that is not there, and would do so convincingly. Use it only where
the roof shape is known — from Overture `roof_shape` (§2.3), or from classification
on VHR imagery once it arrives, where binary flat/non-flat classification reaches
about 92 % accuracy. Until then, flat everywhere is the honest choice and the right
one for two districts out of three.

### 3.4 Staggered terraces are already correct

Each building carries its own `z_base` and `z_roof`, so the stepping between
adjacent Casbah houses renders correctly wherever the footprints are separate. It is
lost only inside merged blocks, which are flagged. Splitting merged blocks is **not**
recommended: it would invent parcel boundaries. Flagging and reporting them, as
V-003 already does, is correct.

---

## 4. New data that is cheap and remote-only

### 4.1 TanDEM-X 12 m — the direct answer to T-003

Copernicus GLO-30 is itself derived from the TanDEM-X WorldDEM, resampled to 30 m.
The **12 m TanDEM-X DEM** is the same mission at its native posting, specified at 2 m
relative height accuracy on flat terrain, and DLR makes it **free for scientific use
by proposal, up to 100,000 km²** — the area of interest is under 2 km².

This is the single highest-value acquisition available:

* it is remote-only, consistent with ADR-0003;
* it is a proposal, like the ESA TPM one already submitted, so the process is known;
* at 12 m the Casbah would hold roughly **0.6 buildings per pixel instead of 3.8**,
  which is the difference between a building sharing a ground measurement with three
  neighbours and having one of its own;
* it tests T-003 directly: if the district-invariant 0.3–0.4 m roughness is DEM noise,
  a finer DEM from the same sensor should change it.

Caveat, and it needs checking before planning around it: the TanDEM-X Science Service
System currently shows **no open Announcement of Opportunity** for the 12 m product.
The 90 m product has an open call and is useless here. Check whether submissions are
accepted outside an AO; if not, the fallback is to note it as unavailable.

### 4.2 Not worth acquiring

* **ALOS AW3D30, NASADEM, ASTER GDEM** — all 30 m. Same sampling limit as GLO-30, no
  gain for this question. Useful only as a fourth opinion on terrain error.
* **GlobalBuildingAtlas** — was planned and never downloaded, so `h_gba` is null
  everywhere and the ensemble runs on three sources rather than four. Worth
  completing for its own sake (ticket G-002's sibling), but it is a height source,
  not a realism improvement.

---

## 5. What only VHR stereo fixes

Track C already exists in the plan; this is why it matters more than it appeared.

Pléiades / Pléiades Neo tri-stereo → **CARS** → point cloud and 0.5 m DSM →
**Bulldozer** → DTM. That chain delivers three things at once:

1. **Terrain at 0.5 m.** Resolves the Casbah's staggered terraces and stepped alleys.
   Closes T-003.
2. **A dense height reference.** Closes the circularity in R-002, where `h_ref` is
   currently derived from `h_ens`.
3. **A point cloud, which unlocks LoD2.** `roofer` (3DBAG, TU Delft) performs fully
   automatic LoD1.2 / LoD1.3 / **LoD2.2** reconstruction from a point cloud plus a
   roofprint polygon, outputs CityJSONSequence, and is the tool behind the national
   3DBAG dataset. It is GPLv3, so outputs must be licensed accordingly — and it is
   already confined to the `_research` variant by the VHR licence anyway.

The plan currently frames Track C as "a dense reference for RQ1". It is more than
that: it is the only route to a model that is realistic in the sense being asked
about here. That argument belongs in the TPM proposal if it can still be amended.

---

## 6. What not to do

| Tempting | Why not |
|---|---|
| Procedural pitched roofs everywhere | Casbah roofs are flat terraces. Straight-skeleton roofs there fabricate the wrong architecture, convincingly. |
| Splitting merged Casbah blocks into houses | Invents parcel boundaries. Flag and report instead (V-003). |
| Upsampling the 30 m DEM to a fine grid | Invents slope detail. `alger3d.raster.resample_match` already refuses it. |
| Facade textures, windows, balconies | Nothing in the data constrains them. |
| Whitewashed Casbah walls as a default | True of the real quarter, but unmeasured here. Offer as a clearly labelled visual option, never as the default render. |
| Google Earth imagery for roof form | Forbidden by ADR-0003 and by its terms. |

The distinction running through this table: **lighting, terrain and atmosphere are
properties of the renderer and invent nothing. Geometry and material are claims about
Algiers and need evidence.**

---

## 7. Sequence

| # | Work | New data | Effort | Ticket |
|---|---|---|---|---|
| 1 | Keep interior rings and MultiPolygon parts | none | S | V-004 |
| 2 | Inspect Overture shape attributes | none | XS | V-005 |
| 3 | Roads: drape, widen by class, render | none | M | V-006 |
| 4 | Validate `w_gap` against tagged street width | none | S | V-006 |
| 5 | Ground tone from Sentinel-2 outside footprints | none | S | M-003 |
| 6 | Check TanDEM-X 12 m availability, submit if open | proposal | M | G-007 |
| 7 | Roof form where `roof_shape` is known | none | M | V-005 |
| 8 | VHR → CARS → Bulldozer → roofer LoD2.2 | gate G4 | L | C-002 |

Items 1–5 need nothing that is not already on disk. Item 6 is a proposal that can run
in parallel, as C-001 did. Item 8 is the existing Track C, with a larger payoff than
the plan currently claims.

**Before any of this:** R-002. The reference sample is derived from `h_ens`, so every
accuracy figure is circular. A more realistic model validated against a manufactured
reference is worth less than a plain one validated against evidence.

---

## Sources

- [roofer — large scale automatic LoD2.2 building reconstruction (3DBAG)](https://github.com/3DBAG/roofer)
- [geoflow gfp-building-reconstruction](https://github.com/geoflow3d/gfp-building-reconstruction)
- [bpypolyskel — straight-skeleton hipped roofs from footprints](https://github.com/prochitecture/bpypolyskel)
- [Deep learning aided web-based procedural modelling of LOD2 city models](https://link.springer.com/article/10.1007/s12145-023-01053-0)
- [Deep learning based roof type classification using very high resolution aerial imagery (ISPRS)](https://d-nb.info/1239827881/34)
- [TanDEM-X Science Service System — proposal submission](https://tandemx-science.dlr.de/cgi-bin/wcm.pl?page=TDM-Proposal-Submission-Procedure)
- [TanDEM-X DEM Announcement of Opportunity (DLR)](https://tandemx-science.dlr.de/pdfs/TD-PD-AO-0033_DEM_Announcement_of_Opportunity.pdf)
- [Copernicus DEM GLO-30 — derivation from TanDEM-X WorldDEM](https://portal.opentopography.org/datasetMetadata?otCollectionID=OT.032021.4326.1)
- [3D modeling of road infrastructures according to CityGML 3.0 and its CityJSON encoding (ISPRS)](https://isprs-archives.copernicus.org/articles/XLVIII-1-W2-2023/63/2023/)
- [Overture Maps — Building schema reference](https://docs.overturemaps.org/schema/reference/buildings/building/)
- [Overture Maps — RoofShape](https://docs.overturemaps.org/schema/reference/buildings/types/roof_shape/)
- [Archnet — Qasba (Algiers): courtyard houses, staggered levels, roof terraces](https://www.archnet.org/sites/6089)
