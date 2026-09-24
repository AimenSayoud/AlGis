# Data Dictionary

Every column produced by the pipeline, with its unit and its datum. Two naming rules
carry meaning and are enforced by tests, not convention:

- **`h_*`** is a height **above local ground**; **`z_*`** is an **absolute elevation**.
- **`*_ell`** is **ellipsoidal** (WGS84). Everything else in `z_*` is **EGM2008
  orthometric**. Conversion is explicit and raises if PROJ lacks the geoid grid
  (ADR-0001).

Working CRS: `EPSG:32631` (UTM 31N). Storage: `EPSG:4326`. Tiles: `EPSG:3857`.

---

## Building table (`buildings_*.parquet`)

### Identity and stratum

| Column | Unit | Datum | Description |
|---|---|---|---|
| `bid` | — | — | Overture GERS identifier. Unique, non-null, stable across phases. |
| `district` | — | — | `bab_el_oued`, `casbah` or `telemly`. Assigned by **representative point**, not centroid (a concave block's centroid can fall in its own courtyard). |
| `split` | — | — | `tune` or `test`, for reference buildings only. Stratified by district, fixed seed. Parameters are chosen on `tune`; every reported number comes from `test`. |

### Morphometrics — the RQ1 predictors

| Column | Unit | Datum | Description |
|---|---|---|---|
| `area_m2` | m² | 32631 | Footprint area. |
| `perimeter_m` | m | 32631 | Footprint perimeter. |
| `compactness` | — | — | Iso-perimetric quotient `4πA/P²`. 1.0 = circle, 0.785 = square, low = ragged. |
| `shared_wall_ratio` | — | — | Share of the boundary within 0.5 m of another building. Near 1 in a medina terrace, 0 for a detached block. |
| `w_gap` | m | 32631 | Street-canyon width: median distance, cast along the **outward façade normal**, to the first building met, capped at 40 m. A façade meeting open ground gets the cap; a fully enclosed footprint gets 0. **Not** a legal street width, and **not** a nearest-neighbour distance — measuring the nearest building in any direction reports the terraced neighbour, not the street. Cross-validated against OSM street network (V-006): in the Casbah medina, `w_gap` tracks tagged/inferred alley width closely with a median difference of 0.79 m [95% CI: 0.53, 1.15] (reflecting small façade entry setbacks). In modern/colonial districts (Bab El Oued, Telemly), median difference is 5.25–6.21 m due to sidewalks, front courtyards, and parking setbacks. |
| `hw_ratio` | — | — | Urban-canyon ratio, height over `w_gap` (gap floored at 1 m). For diagnostics it is computed from the **reference** height, never a modelled one, to avoid circularity. |
| `flag_merged_block` | bool | — | Large Casbah polygon, probably several houses digitised as one. Analysed at block level; never silently split. |

### Transportation & Street Widths (Assumptions for LoD1 Ribbon Surfaces, V-006)

| Highway Class | Assumed Width | Notes |
|---|---|---|
| `motorway` / `trunk` | 12.0–14.0 m | Divided multilane expressways. |
| `primary` | 12.0 m | Major urban arterials. |
| `secondary` | 9.0 m | Secondary connectors. |
| `tertiary` | 7.5 m | District collector streets. |
| `residential` | 6.0 m | Standard two-lane urban streets. |
| `service` | 4.0 m | Alleys, rear access lanes. |
| `pedestrian` | 3.0 m | Commercial pedestrian streets. |
| `footway` / `path` | 2.0–2.5 m | Medina pedestrian alleys. |
| `steps` | 1.8 m | Stepped stairways traversing the Casbah hillside. |


### Terrain

| Column | Unit | Datum | Description |
|---|---|---|---|
| `z_base` | m | EGM2008 | 5th-percentile terrain along the densified footprint boundary — the downhill façade foot. |
| `z_min`, `z_max` | m | EGM2008 | Extremes of boundary terrain. |
| `z_ground_centroid` | m | EGM2008 | Terrain at the footprint centroid. **MapLibre's reference point** — must come from the same DEM as the terrain tiles. |
| `ground_range` | m | — | `z_max − z_min`. How much terrain the one-height-per-building abstraction is hiding. |
| `slope_deg` | ° | — | Terrain slope at the centroid, computed at the DEM's native resolution (never on an upsampled grid). |
| `flag_basement_exceeded` | bool | — | `z_ground_centroid − z_min > 10 m`: the drop exceeds MapLibre's automatic basement, so the viewer shows a gap. CityJSON remains correct (ADR-0005). |

### Heights

All heights are **above local ground**, in metres.

| Column | Source | Licence class | Description |
|---|---|---|---|
| `h_ob25d` | Google Open Buildings 2.5D Temporal v1 | open | Roof from `DTM + h`, q75 over the eroded core, minus `z_base`. |
| `h_gba` | GlobalBuildingAtlas raster | open | Same core/roof logic on the 3 m raster. |
| `h_gba_attr` | GlobalBuildingAtlas LoD1 polygons | open | Attribute height, matched by IoU. |
| `h_glo_nd` | GLO-30 − FABDEM nDSM | **noncommercial** | Coarse; unreliable below 900 m² (`flag_low_support`). Inherits FABDEM's licence. |
| `h_osm` | OSM `building:levels` | open | `levels × 3.0 m` plus allowances. Weak, but independent. |
| `h_vhr` | VHR stereo (CARS + Bulldozer) | **restricted** | Dense reference, Track C only. Derived products only. |
| `h_ref` | Street-level imagery | open | Storeys counted from published photographs. |
| `h_ref_unc` | — | — | 1σ uncertainty of `h_ref`, in metres. |
| `confidence` | — | — | `A` clear, `B` partial, `C` doubtful. Sensitivity runs use A only. |

### Ensemble and rendering

| Column | Unit | Datum | Description |
|---|---|---|---|
| `h_ens` | m | above ground | Ensemble height. Median by default; inverse-MAE weights from the `tune` split in v2. Sources are never overwritten. |
| `h_sd` | m | — | Spread across contributing sources. **Disagreement, not a calibrated uncertainty** — P6b tests whether it behaves like one. |
| `n_src` | count | — | Sources with a finite height. 0 is recorded, not dropped, so completeness stays measurable. |
| `z_roof` | m | EGM2008 | `z_base + h_ens`. Authoritative roof elevation. |
| `render_h` | m | — | `z_roof − z_ground_centroid`. **A rendering artefact only** (ADR-0005). Never used in analysis. |
| `flag_disagree` | bool | — | `h_sd` exceeds one storey. |
| `flag_low_support` | bool | — | Footprint too small for the coarse nDSM to be meaningful. |
| `flag_eroded_fallback` | bool | — | The eroded core collapsed, so the full footprint was used. Concentrated in narrow Casbah houses, and itself a finding. |
| `flag_small` | bool | — | Below the minimum footprint area. |

### Deformation (Track B)

| Column | Unit | Datum | Description |
|---|---|---|---|
| `v_los_asc`, `v_los_desc` | mm/yr | — | Line-of-sight velocity per geometry. **Positive = towards the satellite.** |
| `v_up`, `v_east` | mm/yr | — | Decomposed vertical and east-west velocity, assuming `v_north = 0`. North motion leaks into these; see ADR-0006. |
| `sigma_up`, `sigma_east` | mm/yr | — | Propagated 1σ, assuming independent geometries. |
| `n_insar_pts` | count | — | Coherent points inside the footprint plus a 5 m buffer. |
| `flag_moving` | bool | — | \|v\| exceeds twice the stable-area spread. |

### Change (P8)

| Column | Unit | Datum | Description |
|---|---|---|---|
| `dh_2016_2023` | m | — | Height change between the 2016 and 2023 Google mosaics. Changes below one storey are noise and are labelled as such. |
| `flag_growth`, `flag_new` | bool | — | Gained more than a storey; absent in 2016 and present in 2023. |

---

## Raster layers

| Layer | Resolution | Datum | Notes |
|---|---|---|---|
| `dsm_glo30.tif` | 30 m | EGM2008 | Copernicus DEM, a **DSM** — biased high in dense areas. The open-variant terrain. |
| `dtm_fabdem.tif` | 30 m | EGM2008 | FABDEM, buildings and trees removed. **CC-BY-NC-SA-4.0.** The research-variant terrain. |
| `ob25d_<year>.tif` | 1 m | above ground | Google 2.5D height, presence and fractional count. Native ~0.5 m, effective ~4 m. |
| `gba_height.tif` | 3 m | above ground | GlobalBuildingAtlas height raster. |
| `s2_composite.tif` | 10 m | — | Sentinel-2 L2A summer median, cloud-masked. |
| `v_up.tif`, `v_east.tif` | ~80 m | — | Decomposed velocity, masked by coherence and by layover/shadow. |

All rasters are float32 COGs with nodata **−9999**, so nodata can never round-trip as
0 m elevation.

---

## Files and naming

```
<layer>_<source>_<variant>.<ext>
```

`variant` is `open` (no non-commercial or restricted inputs) or `research`. The variant
is enforced at export time by `alger3d.export.check_variant`, which refuses rather than
trusting the operator.

Vectors are GeoParquet; rasters are COG; the authoritative model is CityJSON 2.0.
