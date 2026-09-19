# ALGER-3D — Pipeline Execution Plan · v0.2

> Technical runbook: repository, environment, conventions, shared package, and one section per
> notebook. Planning, scope, gates and risks: `01_PROJECT_PLAN.md` (v0.2).
>
> **Remote-only:** every input comes from satellite archives, cloud services, open
> repositories and online open-licence photo platforms. No fieldwork, no own photos.
>
> Code blocks are starting skeletons. Check each library's current API/CLI (`--help`, docs)
> on first use and record versions (the run-metadata helper does this automatically).

---

## 0. What changed from v0.1 (technical)

| Area | v0.2 change |
|---|---|
| P1 Earth Engine | Tiled synchronous download at 1 m (`geemap.download_ee_image`) instead of Drive export → notebook runs unattended |
| P3 | New morphometrics: compactness, shared-wall ratio, street-gap width `w_gap`, H/W proxy |
| P5 | Footprint **core erosion** as a tuned parameter (0/1/2 m) with per-building fallback |
| P4/P7 | MapLibre model documented from its shader: base 0 → automatic 10 m basement below centroid terrain; `render_h = z_roof − z_ground_centroid`; flag buildings whose downhill drop > 10 m; CityJSON authoritative |
| P6a | Reference built from Mapillary / Panoramax / KartaView / Wikimedia Commons, queried in code |
| P6b | Diagnostic error models (RQ1), tuning vs held-out split, **metrics registry** |
| P9 | ASF **HyP3** on-demand burst InSAR → MintPy → asc/desc **decomposition (v_up, v_east)**; PS height exploratory only |
| P10 | CARS + Bulldozer in Docker on a Linux worker (T2); VHR becomes dense reference |
| Tooling | `Makefile` (`make all`, `make check`), report generated from registry via Jinja2 |

---

## 1. Pipeline overview

```
P0 setup ─ repo · env · config · AOI frozen · accounts · ADRs
   │
P1 acquire (T1/T2 cloud) ─► data/00_raw + manifest
   │   Overture · GBA · Google 2.5D (GEE) · GLO-30 · FABDEM · OSM · S2 · ICESat-2
   │
P2 harmonise ─► 01_interim  (EPSG:32631, EGM2008, clipped, QA)
P3 footprints ─► footprints + morphometrics (compactness, shared walls, w_gap)
P4 terrain ────► z_base, z_ground_centroid, ground range, basement flag
P5 heights ────► per-source heights (eroded cores), ensemble v1, σ
P6a reference ─► online street-level/Commons review sheet → h_ref
P6b validation ► metrics + diagnostics (RQ1) + metrics_registry.json
P7 model ──────► CityJSON (authoritative) · glTF · PMTiles · terrain tiles · viewer
P8 enrichment ─► roof tint · hillshade · 2016→2023 change
P9  Track B ───► HyP3 bursts (asc, desc) → MintPy → v_LOS → v_up, v_east → buildings
P10 Track C ───► VHR stereo → CARS → Bulldozer → h_vhr → dense reference → re-run P6b
P11 package ───► make all · auto-report from registry · release
```

---

## 2. Repository layout

```
alger3d/
├── README.md
├── Makefile
├── pyproject.toml
├── environment.yml / conda-lock.yml
├── .pre-commit-config.yaml / .gitignore
├── config/
│   ├── config.yaml
│   ├── secrets.example.env
│   ├── cars/                       # CARS configs (P10)
│   └── mintpy/                     # MintPy templates (P9)
├── src/alger3d/
│   ├── config.py  logging_utils.py  manifest.py  aoi.py  crs.py
│   ├── vector.py  raster.py  terrain.py  morphometrics.py
│   ├── heights.py  validation.py  diagnostics.py  registry.py
│   ├── streetlevel.py              # Mapillary / Panoramax / KartaView / Commons queries
│   ├── icesat2.py  insar.py  export.py  qa.py  viz.py
├── notebooks/
│   ├── 00_setup_smoke_test.ipynb
│   ├── 01_acquire_data.ipynb
│   ├── 02_harmonise.ipynb
│   ├── 03_footprints_morphometrics.ipynb
│   ├── 04_terrain_base.ipynb
│   ├── 05_heights_ensemble.ipynb
│   ├── 06a_reference_online.ipynb
│   ├── 06b_validation_diagnostics.ipynb
│   ├── 07_model_export_viewer.ipynb
│   ├── 08_enrichment_temporal.ipynb
│   ├── 09a_insar_hyp3_submit.ipynb
│   ├── 09b_insar_mintpy_decompose.ipynb
│   ├── 10_vhr_stereo.ipynb
│   └── 11_package_report.ipynb
├── scripts/
│   ├── run_notebook.sh             # executes a notebook headless (papermill)
│   ├── cars_run.sh  bulldozer_run.sh
│   └── check_registry_sync.py
├── templates/report.md.j2          # report template: numbers only via {{ reg[...] }}
├── tests/
│   ├── test_crs.py  test_terrain.py  test_heights.py
│   ├── test_morphometrics.py  test_insar_decompose.py  test_registry.py
├── data/                           # git-ignored except manifest, AOI, reference
│   ├── manifest.csv
│   ├── 00_raw/{aoi,overture,gba,google_25d,glo30,fabdem,osm,sentinel2,icesat2,
│   │          sentinel1,vhr,reference}/
│   ├── 01_interim/  02_processed/
│   └── 03_outputs/{model,web,tables,registry}/
├── reports/{figures/p1..p11, runs/, validation_report.md, final_report.md}
└── docs/{phase_log.md, data_dictionary.md, ATTRIBUTION.md, decisions/}
```

`.gitignore`:

```gitignore
data/**
!data/manifest.csv
!data/00_raw/aoi/**
!data/00_raw/reference/**
!data/03_outputs/registry/**
.env
.ipynb_checkpoints/
__pycache__/
```

---

## 3. Environment and tooling

### 3.1 `environment.yml`

```yaml
name: alger3d
channels: [conda-forge]
dependencies:
  - python=3.11
  - gdal>=3.8
  - rasterio
  - rioxarray
  - xarray
  - geopandas>=1.0
  - shapely>=2.0
  - pyproj
  - pyogrio
  - pyarrow
  - duckdb
  - exactextract
  - numpy
  - scipy
  - pandas
  - statsmodels
  - scikit-learn
  - pystac-client
  - odc-stac
  - earthengine-api
  - geemap
  - geedim
  - earthaccess
  - asf_search
  - hyp3_sdk
  - h5py
  - requests
  - trimesh
  - mapbox_earcut
  - tippecanoe
  - jinja2
  - papermill
  - jupyterlab
  - jupytext
  - nbstripout
  - matplotlib
  - folium
  - pytest
  - ruff
  - pre-commit
  - pip
  - pip:
      - overturemaps
      - cjio
      - rio-rgbify
      - pmtiles
      - -e .
```

Separate environments (T2 or local if possible): **MintPy** (`conda create -n mintpy -c
conda-forge mintpy`), **CARS / Bulldozer** (Docker images or pip in a Linux env).

### 3.2 `Makefile`

```makefile
NB = notebooks
RUN = scripts/run_notebook.sh

.PHONY: env test check p0 p1 p2 p3 p4 p5 p6 p7 p8 p9 p10 report all

env:
	conda env create -f environment.yml || conda env update -f environment.yml
test:
	pytest -q
check: test
	python scripts/check_registry_sync.py
p0: ; $(RUN) $(NB)/00_setup_smoke_test.ipynb
p1: ; $(RUN) $(NB)/01_acquire_data.ipynb
p2: ; $(RUN) $(NB)/02_harmonise.ipynb
p3: ; $(RUN) $(NB)/03_footprints_morphometrics.ipynb
p4: ; $(RUN) $(NB)/04_terrain_base.ipynb
p5: ; $(RUN) $(NB)/05_heights_ensemble.ipynb
p6: ; $(RUN) $(NB)/06b_validation_diagnostics.ipynb     # 06a is a manual review step
p7: ; $(RUN) $(NB)/07_model_export_viewer.ipynb
p8: ; $(RUN) $(NB)/08_enrichment_temporal.ipynb
p9: ; $(RUN) $(NB)/09b_insar_mintpy_decompose.ipynb     # 09a submits cloud jobs once
p10: ; $(RUN) $(NB)/10_vhr_stereo.ipynb
report: ; $(RUN) $(NB)/11_package_report.ipynb
all: p2 p3 p4 p5 p6 p7 p8 report check
```

`scripts/run_notebook.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail
nb="$1"; out="reports/runs/$(basename "${nb%.ipynb}")_$(date +%Y%m%dT%H%M%S).ipynb"
papermill "$nb" "$out" --cwd notebooks
```

P1 (downloads) and 06a (human review of online photos) are run deliberately, not in `make all`.

### 3.3 Secrets (`.env`)

```
GEE_PROJECT=...
EARTHDATA_USERNAME=...        # also used by ASF / HyP3
EARTHDATA_PASSWORD=...
MAPILLARY_TOKEN=...           # client access token from Mapillary developer dashboard
CDSE_USERNAME=...             # optional (openEO / S3)
CDSE_PASSWORD=...
```

---

## 4. Conventions

| Item | Rule |
|---|---|
| Work CRS | `EPSG:32631` |
| Storage / web | `EPSG:4326` / `EPSG:3857` |
| Vertical | internal Z = EGM2008; ellipsoidal columns end with `_ell` |
| Heights | `h_*` above ground; `z_*` absolute; metres |
| Id | `bid` = Overture GERS id |
| Sources | `h_ob25d`, `h_gba`, `h_glo_nd`, `h_osm`, `h_vhr`, `h_ref`, `h_ps` (exploratory) |
| Ensemble | `h_ens`, `h_sd`, `n_src`, `z_base`, `z_roof`, `render_h` |
| Morphometrics | `compactness`, `shared_wall_ratio`, `w_gap`, `hw_ratio`, `slope_deg`, `ground_range` |
| Deformation | `v_los_asc`, `v_los_desc`, `v_up`, `v_east` (mm/yr), `n_insar_pts` |
| Flags | `flag_small`, `flag_merged_block`, `flag_low_support`, `flag_disagree`, `flag_basement_exceeded`, `flag_eroded_fallback` |
| Splits | `split` ∈ {`tune`, `test`} for reference buildings (fixed seed) |
| Files | vectors GeoParquet, rasters COG float32 nodata −9999, `<layer>_<source>_<variant>.<ext>` |

---

## 5. Configuration (`config/config.yaml`)

```yaml
project: alger3d
crs: {work: "EPSG:32631", geo: "EPSG:4326", web: "EPSG:3857"}
aoi:
  file: data/00_raw/aoi/aoi.geojson
  districts: data/00_raw/aoi/districts.geojson     # column: district
  buffer_m: 300
paths:
  raw: data/00_raw
  interim: data/01_interim
  processed: data/02_processed
  outputs: data/03_outputs
  figures: reports/figures
  manifest: data/manifest.csv
  registry: data/03_outputs/registry/metrics_registry.json
sources:
  google_25d:
    collection: "GOOGLE/Research/open-buildings-temporal/v1"
    years: [2016, 2019, 2023]
    download_scale_m: 1.0            # effective res is ~4 m; 1 m keeps edges, fits downloads
    presence_thresholds: [0.3, 0.5, 0.7]
  s2:
    stac: "https://earth-search.aws.element84.com/v1"
    collection: "sentinel-2-l2a"
    datetime: "2025-06-01/2025-09-30"
    max_cloud: 10
  icesat2: {products: [ATL03, ATL08], start: "2018-10-01"}
  streetlevel:
    search_radius_m: 40
    platforms: [mapillary, panoramax, kartaview, commons]
  sentinel1:
    start: "2017-01-01"
    end: "2026-06-30"
    max_temporal_baseline_days: 48
    looks: "10x2"                     # check allowed values in HyP3 docs
footprints:
  min_area_m2: 15
  merged_block_area_m2: 600
  shared_wall_tol_m: 0.5
  gap_max_m: 40
heights:
  erosion_candidates_m: [0.0, 1.0, 2.0]
  min_core_area_m2: 12
  quantile_roof: 0.75
  quantile_base: 0.05
  boundary_step_m: 2.0
  floor_height_m: 3.0
  min_height_m: 2.5
  max_height_m: 120
render:
  maplibre_basement_m: 10.0           # from MapLibre shader: base<=0 → 10 m below centroid terrain
terrain: {dtm_research: fabdem, dtm_open: glo30}
validation:
  n_draw: 120
  strata: {bab_el_oued: 40, casbah: 45, telemly: 35}
  tune_fraction: 0.4
  seed: 42
  n_bootstrap: 2000
```

`config.py`, `logging_utils.py` and the standard first notebook cell are unchanged from v0.1
(path resolution from project root; run metadata = git commit, package versions, timestamp).

```python
# %% Parameters (first cell of every notebook, tagged "parameters" for papermill)
PHASE = "p5"
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d import registry
cfg = load_config(); log = get_logger(PHASE); write_run_metadata(cfg, PHASE)
CRS = cfg["crs"]["work"]
```

---

## 6. Shared package — key modules

### 6.1 `manifest.py`

```python
import csv, hashlib, datetime as dt
from pathlib import Path

FIELDS = ["path", "source", "url", "version", "licence", "retrieved_utc", "sha256", "notes"]

def sha256(p: Path, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()

def register(cfg, path: Path, source: str, url: str, licence: str, version="", notes=""):
    mf = cfg.root / cfg["paths"]["manifest"]
    new = not mf.exists()
    with open(mf, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(dict(path=str(Path(path).resolve().relative_to(cfg.root)), source=source,
                        url=url, version=version, licence=licence,
                        retrieved_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                        sha256=sha256(Path(path)), notes=notes))
```

### 6.2 `aoi.py`, `crs.py`, `raster.py`, `qa.py`

As in v0.1: `load_aoi`, `aoi_buffered`, `bbox_wgs84`, `load_districts`; geoid conversion
`ell_to_egm08` / `egm08_to_ell` via `EPSG:4979 ↔ EPSG:4326+3855` (needs the PROJ EGM2008
grid; the test must fail if the grid is missing); `clip_reproject`, `write_cog`,
`sample_points`; `assert_crs`, `assert_range`, `assert_unique`.

### 6.3 `terrain.py`

```python
import numpy as np
from shapely import segmentize, get_coordinates
from .raster import sample_points

def _outer_ring(geom):
    g = geom if geom.geom_type == "Polygon" else max(geom.geoms, key=lambda p: p.area)
    return g.exterior

def boundary_z(geom, dtm, step_m=2.0) -> np.ndarray:
    xy = get_coordinates(segmentize(_outer_ring(geom), step_m))
    z = sample_points(dtm, xy[:, 0], xy[:, 1])
    return z[np.isfinite(z)]

def base_attributes(gdf, dtm, step_m=2.0, q=0.05):
    """Return z_base (low quantile on boundary), z_min, z_max, z_ground_centroid."""
    zb, zmin, zmax = [], [], []
    for geom in gdf.geometry.values:
        z = boundary_z(geom, dtm, step_m)
        zb.append(np.quantile(z, q) if z.size else np.nan)
        zmin.append(z.min() if z.size else np.nan)
        zmax.append(z.max() if z.size else np.nan)
    c = gdf.geometry.centroid
    zc = sample_points(dtm, c.x.values, c.y.values)
    return np.array(zb), np.array(zmin), np.array(zmax), zc

def slope_aspect(dtm):
    rx, ry = dtm.rio.resolution()
    dzdy, dzdx = np.gradient(dtm.values, abs(ry), rx)
    dzdy = -dzdy
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    aspect = (np.degrees(np.arctan2(-dzdx, -dzdy)) + 360) % 360   # downslope direction
    return dtm.copy(data=slope), dtm.copy(data=aspect)
```

### 6.4 `morphometrics.py` (RQ1 predictors, all from open vectors)

```python
import numpy as np
import geopandas as gpd
from shapely import STRtree, segmentize, get_coordinates, distance, points

def compactness(gdf):                        # iso-perimetric quotient, 1 = circle
    return 4 * np.pi * gdf.area / gdf.length ** 2

def shared_wall_and_gap(gdf, step_m=2.0, tol=0.5, gap_max=40.0):
    """
    For each footprint, sample its boundary every `step_m` and measure the distance to the
    nearest *other* building.
      shared_wall_ratio = share of samples closer than `tol` (party walls)
      w_gap             = median distance of the remaining samples (street/courtyard width proxy)
    """
    geoms = gdf.geometry.values
    tree = STRtree(geoms)
    swr, gap = np.full(len(gdf), np.nan), np.full(len(gdf), np.nan)
    for i, g in enumerate(geoms):
        ring = g.exterior if g.geom_type == "Polygon" else max(g.geoms, key=lambda p: p.area).exterior
        pts = points(get_coordinates(segmentize(ring, step_m)))
        cand = [j for j in tree.query(g.buffer(gap_max)) if j != i]
        if not cand:
            swr[i], gap[i] = 0.0, gap_max
            continue
        d = np.min(np.stack([distance(pts, geoms[j]) for j in cand]), axis=0)
        shared = d < tol
        swr[i] = shared.mean()
        open_d = d[~shared]
        gap[i] = np.median(np.minimum(open_d, gap_max)) if open_d.size else 0.0
    return swr, gap

def hw_ratio(h, w_gap, w_min=1.0):
    return h / np.maximum(w_gap, w_min)
```

`w_gap` is a proxy (distance to the facing building, not true street width); document this.
Test with a synthetic row of blocks separated by a known 3 m alley.

### 6.5 `heights.py`

```python
import numpy as np
import pandas as pd
import geopandas as gpd
from exactextract import exact_extract

def robust_core(gdf: gpd.GeoDataFrame, erode_m: float, min_core_area: float):
    """Negative buffer to keep the roof plateau; fall back to original if the core vanishes."""
    out = gdf.copy()
    if erode_m <= 0:
        out["flag_eroded_fallback"] = False
        return out
    core = gdf.geometry.buffer(-erode_m)
    bad = core.is_empty | (core.area < min_core_area)
    out["geometry"] = core.where(~bad, gdf.geometry)
    out["flag_eroded_fallback"] = bad.values
    return out

def zonal(raster, gdf, ops, id_col="bid") -> pd.DataFrame:
    """ops like ["median", "quantile(q=0.75)", "count", "frac"] — verify op names in exactextract docs."""
    return exact_extract(raster, gdf[[id_col, "geometry"]], ops,
                         include_cols=[id_col], output="pandas")

def absolute_roof_raster(h_da, dtm_da):
    """z_abs(x, y) = DTM(x, y) + h(x, y), DTM bilinear-resampled onto the height grid."""
    from rasterio.enums import Resampling
    return h_da + dtm_da.rio.reproject_match(h_da, resampling=Resampling.bilinear)

def clip_height(h, cfg):
    lo, hi = cfg["heights"]["min_height_m"], cfg["heights"]["max_height_m"]
    return np.where((h >= lo) & (h <= hi), h, np.nan)

def ensemble(df, cols, weights=None):
    H = df[cols].to_numpy(float)
    n = np.isfinite(H).sum(1)
    if weights is None:
        h = np.nanmedian(H, 1)
    else:
        W = np.array([weights[c] for c in cols])[None, :] * np.isfinite(H)
        h = np.nansum(np.nan_to_num(H) * W, 1) / np.where(W.sum(1) > 0, W.sum(1), np.nan)
    return h, np.nanstd(H, 1), n

def render_height_maplibre(z_roof, z_ground_centroid, min_h=2.5):
    """
    MapLibre (terrain on): top = terrain(centroid) + height; with base<=0 the bottom is
    terrain(centroid) - 10 m. So height must be relative to the centroid terrain of the SAME DEM
    used for the terrain tiles. Do not pass negative bases (they are clamped to 0).
    """
    return np.maximum(z_roof - z_ground_centroid, min_h)
```

### 6.6 Core tests (write before P4/P5)

```python
# tests/test_heights.py
import numpy as np, pytest, xarray as xr, geopandas as gpd, rioxarray  # noqa
from shapely.geometry import box
from alger3d.terrain import base_attributes
from alger3d.heights import absolute_roof_raster, render_height_maplibre

def _dtm(res=0.5, n=200, slope=0.25):
    x = np.arange(n) * res + res / 2
    y = (np.arange(n) * res + res / 2)[::-1]
    X, Y = np.meshgrid(x, y)
    da = xr.DataArray(100 + slope * X, coords={"y": y, "x": x}, dims=("y", "x"))
    return da.rio.write_crs("EPSG:32631"), X, Y

def test_flat_roof_on_25pct_slope():
    dtm, X, Y = _dtm()
    roof = 120.0
    inside = (X > 40) & (X < 60) & (Y > 40) & (Y < 60)
    h = xr.where(inside, roof - dtm, np.nan).rio.write_crs("EPSG:32631")
    assert np.nanmedian(absolute_roof_raster(h, dtm).values) == pytest.approx(roof, abs=0.05)
    gdf = gpd.GeoDataFrame({"bid": ["a"]}, geometry=[box(40, 40, 60, 60)], crs="EPSG:32631")
    zb, zmin, zmax, zc = base_attributes(gdf, dtm, step_m=1.0, q=0.0)
    assert zb[0] == pytest.approx(110.0, abs=0.2)          # downhill edge
    assert zc[0] == pytest.approx(112.5, abs=0.2)          # centroid ground
    rh = render_height_maplibre(roof, zc[0])
    assert zc[0] + rh == pytest.approx(roof, abs=0.01)     # MapLibre roof lands at z_roof
    assert zc[0] - 10.0 <= zb[0]                           # basement covers downhill drop
```

`tests/test_crs.py` (geoid grid present), `test_morphometrics.py` (known alley width),
`test_insar_decompose.py` (synthetic v_up/v_east recovered), `test_registry.py`.

### 6.7 `registry.py` — no hand-typed numbers

```python
import json
from pathlib import Path

def _path(cfg) -> Path:
    p = cfg.root / cfg["paths"]["registry"]
    p.parent.mkdir(parents=True, exist_ok=True)
    return p

def load(cfg) -> dict:
    p = _path(cfg)
    return json.loads(p.read_text()) if p.exists() else {}

def put(cfg, key: str, value, phase: str, note: str = ""):
    """Store a scalar/dict under a dotted key, e.g. 'p6.casbah.h_ens.mae'."""
    reg = load(cfg)
    reg[key] = {"value": value, "phase": phase, "note": note}
    _path(cfg).write_text(json.dumps(reg, indent=2, sort_keys=True, default=float))

def put_table(cfg, df, key_cols, value_cols, prefix, phase, ndigits=2):
    for _, r in df.iterrows():
        base = ".".join([prefix, *[str(r[c]) for c in key_cols]])
        for v in value_cols:
            put(cfg, f"{base}.{v}", round(float(r[v]), ndigits), phase)
```

`scripts/check_registry_sync.py`: (1) re-render the report template and fail if the
committed report differs; (2) fail if `templates/report.md.j2` contains bare decimal numbers
outside `{{ … }}` (regex), so numbers can only enter via the registry.

### 6.8 `validation.py` and `diagnostics.py`

```python
# validation.py
import numpy as np, pandas as pd

def metrics(pred, ref):
    e = np.asarray(pred, float) - np.asarray(ref, float)
    e = e[np.isfinite(e)]
    if e.size == 0:
        return dict(n=0, bias=np.nan, mae=np.nan, rmse=np.nan, nmad=np.nan)
    return dict(n=e.size, bias=e.mean(), mae=np.abs(e).mean(),
                rmse=np.sqrt((e ** 2).mean()),
                nmad=1.4826 * np.median(np.abs(e - np.median(e))))

def bootstrap_ci(pred, ref, stat="mae", n=2000, seed=42):
    rng = np.random.default_rng(seed)
    p, r = np.asarray(pred, float), np.asarray(ref, float)
    ok = np.isfinite(p) & np.isfinite(r); p, r = p[ok], r[ok]
    if len(r) < 5:
        return (np.nan, np.nan)
    vals = [metrics(p[i], r[i])[stat] for i in (rng.integers(0, len(r), len(r)) for _ in range(n))]
    return tuple(np.quantile(vals, [0.025, 0.975]))

def metrics_table(df, pred_cols, ref_col, by="district"):
    rows = []
    for g, sub in df.groupby(by):
        for c in pred_cols:
            m = metrics(sub[c], sub[ref_col]); lo, hi = bootstrap_ci(sub[c], sub[ref_col])
            rows.append({by: g, "source": c, **m, "mae_ci_lo": lo, "mae_ci_hi": hi})
    return pd.DataFrame(rows)
```

```python
# diagnostics.py — RQ1: why do products fail?
import numpy as np
import statsmodels.formula.api as smf

PREDICTORS = "slope_deg + np.log(area_m2) + compactness + shared_wall_ratio + hw_ratio + flag_merged_block"

def error_model(df, source, ref_col="h_ref"):
    d = df.assign(err=df[source] - df[ref_col], abserr=lambda x: x.err.abs()).dropna(
        subset=["err", "slope_deg", "area_m2", "compactness", "shared_wall_ratio", "hw_ratio"])
    bias_m = smf.ols(f"err ~ {PREDICTORS}", data=d).fit(cov_type="HC3")        # signed bias
    abs_m = smf.quantreg(f"abserr ~ {PREDICTORS}", data=d).fit(q=0.5)          # median |error|
    return bias_m, abs_m, len(d)
```

With only the street-level reference (n ≈ 60), fit at most 3–4 predictors and report
univariate relationships with CIs; with the VHR reference (n in the hundreds+), fit the full
model plus a cross-validated random forest with permutation importance as a robustness check.
Use `hw_ratio` computed with the **reference** height to avoid circularity.

### 6.9 `streetlevel.py` — online reference imagery

```python
import os, requests

def mapillary_images(lon, lat, r_deg=0.0004, token=None):
    token = token or os.environ["MAPILLARY_TOKEN"]
    bbox = f"{lon-r_deg},{lat-r_deg},{lon+r_deg},{lat+r_deg}"
    url = "https://graph.mapillary.com/images"
    params = {"access_token": token, "bbox": bbox, "limit": 50,
              "fields": "id,captured_at,compass_angle,computed_geometry,thumb_1024_url"}
    return requests.get(url, params=params, timeout=30).json().get("data", [])

def commons_images(lon, lat, radius_m=40):
    params = {"action": "query", "list": "geosearch", "gscoord": f"{lat}|{lon}",
              "gsradius": radius_m, "gsnamespace": 6, "gslimit": 50, "format": "json"}
    r = requests.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=30)
    return r.json().get("query", {}).get("geosearch", [])

# panoramax_images / kartaview_images: implement against their public APIs
# (Panoramax exposes a STAC-style search endpoint; verify URL and parameters in its docs).
```

Respect each platform's terms and rate limits; store only image ids, URLs, licence and your
storey counts, not the images.

### 6.10 `insar.py` — asc/desc decomposition

```python
import numpy as np

def los_unit_vectors(incidence_deg, azimuth_deg):
    """
    Return (east, north, up) components of the LOS unit vector.
    Use the incidence/azimuth angle *convention of your processor* (MintPy geometry files
    define azimuthAngle explicitly) and validate the sign with the synthetic test.
    """
    inc, az = np.radians(incidence_deg), np.radians(azimuth_deg)
    e = -np.sin(inc) * np.cos(az)
    n = np.sin(inc) * np.sin(az)
    u = np.cos(inc)
    return e, n, u

def decompose_up_east(v_asc, v_desc, unit_asc, unit_desc):
    """Solve for v_east, v_up per pixel assuming v_north ≈ 0 (weakly observed by SAR)."""
    (ea, _, ua), (ed, _, ud) = unit_asc, unit_desc
    det = ea * ud - ed * ua
    v_east = (v_asc * ud - v_desc * ua) / det
    v_up = (ea * v_desc - ed * v_asc) / det
    return v_up, v_east
```

The test builds LOS velocities from a known (v_up, v_east) with the unit vectors, then checks
recovery. If the recovered sign flips, fix `los_unit_vectors` to your processor's convention.

---

## 7. Phases — notebook by notebook

Each: **Goal · Tier · Inputs → Outputs · Steps · QA · Registry keys · Figures**.

---

### P0 — `00_setup_smoke_test.ipynb` (T1)

1. Repo layout, env, Makefile, pre-commit, package skeleton, tests.
2. AOI drawn remotely over OSM + Sentinel-2 true colour; `districts.geojson`. Commit.
3. Smoke test: imports + versions; GDAL COG driver; PROJ EGM2008 grid; `ee.Initialize`;
   `earthaccess.login(strategy="environment")`; `hyp3_sdk.HyP3()` login; Mapillary token
   test call.
4. **G0:** Google 2.5D returns pixels for the AOI (`reduceRegion` count > 0); GBA tile found.
5. ADRs 0001–0006.

**QA:** AOI valid, single polygon, 1–2.5 km²; districts cover AOI (sym. diff. < 1 %).
**Registry:** `p0.aoi.area_km2`, `p0.districts.<name>.area_km2`.

---

### P1 — `01_acquire_data.ipynb` (T1 + T2 cloud)

All downloads in code; each file → `register(...)`.

**Overture**

```python
import subprocess
w, s, e, n = bbox_wgs84(cfg)
out = cfg.path("raw", "overture", "buildings.parquet")
subprocess.run(["overturemaps", "download", f"--bbox={w},{s},{e},{n}",
                "-f", "geoparquet", "--type=building", "-o", str(out)], check=True)
register(cfg, out, "Overture buildings", "overturemaps CLI", "ODbL", version="<release id>")
```

**Google Open Buildings 2.5D — synchronous tiled download (no Drive, no manual step)**

```python
import ee, geemap
ee.Initialize(project=os.environ["GEE_PROJECT"])
g = cfg["sources"]["google_25d"]
region = ee.Geometry.Rectangle(list(bbox_wgs84(cfg)), proj="EPSG:4326", geodesic=False)
col = ee.ImageCollection(g["collection"]).filterBounds(region)
for year in g["years"]:
    img = (col.filter(ee.Filter.calendarRange(year, year, "year")).mosaic()
              .select(["building_presence", "building_height", "building_fractional_count"])
              .toFloat())
    out = cfg.path("raw", "google_25d", f"ob25d_{year}_1m.tif")
    geemap.download_ee_image(img, filename=str(out), region=region,
                             crs=cfg["crs"]["work"], scale=g["download_scale_m"])
    register(cfg, out, "Google Open Buildings 2.5D Temporal v1", g["collection"],
             "CC-BY-4.0 + ODbL", version=str(year), notes="1 m resample of 0.5 m raster")
```
`download_ee_image` (geedim) splits large requests into tiles. If it fails, fall back to
`Export.image.toDrive` + a polling loop (`while task.active(): time.sleep(30)`) + Drive API
download — still unattended.

**GlobalBuildingAtlas** — download AOI tiles (polygons/LoD1 + height raster) from the official
distribution linked in `github.com/zhu-xlab/GlobalBuildingAtlas`; record file names, version
and licence text.

**Copernicus GLO-30** (tile N36 E003)

```bash
aws s3 cp --no-sign-request \
 s3://copernicus-dem-30m/Copernicus_DSM_COG_10_N36_00_E003_00_DEM/Copernicus_DSM_COG_10_N36_00_E003_00_DEM.tif \
 data/00_raw/glo30/
```
(Alternatively from CDSE with your account. Check the key if the listing differs.)

**FABDEM** — `N30E000-N40E010_FABDEM_V1-0.zip` from data.bris; extract `N36E003_FABDEM_V1-0.tif`;
licence **CC-BY-NC-SA-4.0**.

**OSM** (buildings + streets) via Overpass; save raw JSON; register (ODbL).

**Sentinel-2 L2A summer median** via STAC + `odc.stac.load` (10 m, UTM 31N, SCL mask) — same
code as v0.1; record item ids in `notes`. (Equivalent openEO/CDSE workflow acceptable.)

**ICESat-2** ATL03 + ATL08 via `earthaccess.search_data(... bounding_box=bbox_wgs84(cfg))`
+ `earthaccess.download`. Expect only a few granules crossing the AOI.

**QA:** each raw file has a manifest row; coverage table layer → intersects AOI → count.
**Registry:** `p1.<layer>.n_files`, `p1.icesat2.n_granules`.
**Figure:** `p1/coverage_overview.png`.

---

### P2 — `02_harmonise.ipynb` (T1)

1. Rasters → UTM 31N, clipped to buffered AOI: `dsm_glo30.tif`, `dtm_fabdem.tif`,
   `ob25d_<year>.tif`, `gba_height.tif`, `s2_composite.tif`. No spline upsampling.
2. Vectors → UTM 31N, clipped: Overture, GBA polygons, OSM buildings (+ `building:levels`),
   OSM streets.
3. Datum register in `data_dictionary.md` (GLO-30/FABDEM EGM2008; ICESat-2 ellipsoidal).
4. Sanity: GLO-30 − FABDEM ≈ 0 on open ground, positive on built areas; offset of tens of
   metres anywhere = datum error → stop.

**Registry:** `p2.glo30_minus_fabdem.open_ground_median`, `.built_median`.

---

### P3 — `03_footprints_morphometrics.ipynb` (T1)

1. Base = Overture; `bid = id`; `make_valid`; explode (keep largest part); drop
   `area < min_area_m2` (count logged); clip to AOI; district by centroid.
2. GBA comparison (IoU match); GBA-only buildings flagged `src_gba_only`.
3. `flag_merged_block = casbah & area > merged_block_area_m2`.
4. Morphometrics: `area_m2`, `perimeter_m`, `compactness`, `shared_wall_ratio`, `w_gap`
   (`morphometrics.shared_wall_and_gap`, computed on the **full buffered** building set so
   edge buildings see their neighbours).
5. OSM levels by largest-overlap join → `levels_osm`.
6. No geometric regularisation inside the Casbah.

**QA:** `bid` unique; valid; distributions per district plausible (Casbah: high
`shared_wall_ratio`, small `w_gap`).
**Registry:** counts per district, share merged blocks, median `w_gap` and
`shared_wall_ratio` per district, Overture–GBA match rate.
**Figures:** `p3/morphometrics_by_district.png`, `p3/casbah_merged_blocks.png`.

---

### P4 — `04_terrain_base.ipynb` (T1)

1. DTM variants: `research` = FABDEM; `open` = GLO-30 (a DSM; biased high in dense areas —
   stated).
2. `slope_aspect` at native 30 m.
3. `base_attributes` per building and variant → `z_base`, `z_min`, `z_max`,
   `z_ground_centroid`; `ground_range = z_max − z_min`; `slope_deg` at centroid.
4. `flag_basement_exceeded = (z_ground_centroid − z_min) > render.maplibre_basement_m`
   (these would show a downhill gap in MapLibre; list them).

**QA:** finite `z_base` 100 %; `z_base ≤ z_ground_centroid` ≥ 99 %.
**Registry:** share `flag_basement_exceeded`, median `ground_range` per district.

---

### P5 — `05_heights_ensemble.ipynb` (T1)

1. **Reference split first:** load `reference_sample.csv` if it exists (P6a can run before
   finishing P5); assign `split` ∈ {tune, test} stratified by district (seed).
2. **Google 2.5D (2023):** for each presence threshold × erosion candidate:
   mask `h` where presence < thr → `z_abs = absolute_roof_raster(h, dtm)` → zonal
   `quantile(q=0.75)` on `robust_core(gdf, erode_m)` → `z_roof_ob25d` →
   `h_ob25d = z_roof − z_base`. Choose (thr, erode) minimising MAE on **tune** refs (or, before
   refs exist, pick defaults 0.5 / 1.0 m and revisit). Log the grid to the registry.
3. **GBA:** same core/roof logic on the 3 m raster → `h_gba`; also `h_gba_attr` from LoD1
   polygons via IoU match.
4. **GLO-30 nDSM:** `GLO30 − FABDEM` zonal q75 → `h_glo_nd` (`flag_low_support` < 900 m²).
5. **OSM:** `h_osm = levels × 3.0 + 1.0`.
6. **Ensemble v1** (median) over available sources → `h_ens`, `h_sd`, `n_src`;
   `z_roof = z_base + h_ens`; `render_h = render_height_maplibre(z_roof, z_ground_centroid)`;
   `flag_disagree = h_sd > floor_height`.
7. **G1:** share `n_src ≥ 2`.

**Registry:** tuning grid results, chosen parameters, completeness per district, G1 value.
**Figures:** height maps per source, pairwise scatter, disagreement map, erosion sensitivity.

---

### P6a — `06a_reference_online.ipynb` (T1 + human review, remote)

1. Stratified random draw of `n_draw` buildings (seed; exclude `flag_small`).
2. For each: query Mapillary, Panoramax, KartaView, Wikimedia Commons within
   `search_radius_m` of the footprint (and along its street-facing edges). Save hits
   (`platform`, `image_id`, `url`, `captured_at`, `compass`, `licence`) to
   `reference_candidates.parquet`.
3. Build an HTML review sheet (folium map + per-building image links sorted by facing angle).
4. **Human review** (remote, on screen): fill `reference_sample.csv` with `bid`, `storeys`,
   `tall_ground_floor`, `parapet`, `h_ref`, `h_ref_unc`, `evidence_ids`, `confidence`
   (A clear / B partial / C doubtful). Rule:
   `h_ref = storeys × 3.0 (+0.5–1.0 tall ground floor) (+1.0 parapet)`.
5. Unassessable → `h_ref = NaN` with reason (never substitute a neighbour).
6. Coverage bias: compare assessed vs not-assessed on area, district, slope, shared walls.
7. Google Earth may be opened to sanity-check a doubtful case visually, but it is **not
   recorded as evidence**.

**Gate G6:** ≥ 60 assessed.
**Registry:** `p6a.<district>.n_assessed`, coverage-bias statistics.

---

### P6b — `06b_validation_diagnostics.ipynb` (T1)

1. **Reference comparison** on the **test** split: `metrics_table(...)` per district × source
   (`h_ob25d`, `h_gba`, `h_glo_nd`, `h_osm`, `h_ens`) with bootstrap CIs; confidence-A-only
   sensitivity run.
2. **ICESat-2** (`icesat2.py`): high-confidence ATL03 photons, ATL08 classes where available;
   `ell_to_egm08`; photons inside eroded cores → roof p90 vs `z_roof_*`; ground photons
   within 20 m outside buildings vs DTM (DTM error on slopes).
3. **Ensemble v2:** weights fitted on **tune** (inverse MAE per source × district type),
   evaluated on **test** → **G2**. Calibration: share of refs within `h_ens ± h_sd`.
4. **Diagnostics (RQ1):** `diagnostics.error_model` per source; partial-dependence plots of
   error vs slope, `hw_ratio`, compactness, `shared_wall_ratio`, area; **G3**.
5. Write everything to the registry with `put_table`; save tables to `03_outputs/tables/`.

**Figures:** error by district/source (dots + CI), error vs each predictor, ICESat-2 profiles,
calibration plot.

---

### P7 — `07_model_export_viewer.ipynb` (T1)

1. **Web buildings:** GeoJSON (EPSG:4326) with `bid, district, h_ens, h_sd, n_src, render_h,
   flag_basement_exceeded` → `tippecanoe -o buildings.pmtiles -l buildings -Z13 -z17
   --drop-densest-as-needed --force buildings.geojson`.
2. **Terrain tiles from the same DTM** used for `z_ground_centroid`:
   `gdalwarp -t_srs EPSG:3857 -r bilinear` → `rio rgbify -b -10000 -i 0.1 --min-z 11 --max-z 15`
   → `pmtiles convert` (verify flags with `--help`).
3. **Viewer:** MapLibre style with `raster-dem` (`encoding: "mapbox"`), `terrain`, hillshade,
   `fill-extrusion` with `fill-extrusion-height: ["get","render_h"]`,
   `fill-extrusion-base: 0` (keeps MapLibre's 10 m basement), colour by `h_ens`, outline or
   hatch for `flag_basement_exceeded`. Serve with `python -m http.server`.
4. **Visual checklist** (screenshots saved): 10 steepest buildings, 10 Casbah blocks,
   10 random, all flagged-basement buildings.
5. **CityJSON (authoritative)** — absolute `z_base`/`z_roof`, EPSG:32631 + EGM2008
   (compound CRS noted in metadata); LoD1 `Solid` with Ground/Roof/Wall semantics;
   attributes (heights, σ, sources, district, morphometrics); `cjio … validate`.
6. **glTF** per district via trimesh; optional Cesium prototype with `_ell` heights.

**Registry:** `p7.n_buildings_exported`, `p7.cityjson.valid`.

---

### P8 — `08_enrichment_temporal.ipynb` (T1)

1. Roof tint from S2 composite (zonal median → hex), blended with height palette.
2. Hillshade styling; sun direction for Algiers afternoon.
3. Temporal: repeat P5 Google step for 2016 and 2019 → `dh_2016_2023`, `flag_growth`
   (> 1 storey), `flag_new`; year toggle in viewer. Changes < 1 storey = noise (stated).

**Registry:** share `flag_growth`, `flag_new` per district.

---

### P9 — Track B: Sentinel-1 deformation (T2 cloud → T1)

**09a — `09a_insar_hyp3_submit.ipynb`**

```python
import asf_search as asf, hyp3_sdk as sdk
wkt = load_aoi(cfg, crs=4326).geometry.iloc[0].wkt
s1 = cfg["sources"]["sentinel1"]
bursts = {}
for direction in ["ASCENDING", "DESCENDING"]:
    res = asf.search(dataset=asf.DATASET.SLC_BURST, intersectsWith=wkt,
                     flightDirection=direction, start=s1["start"], end=s1["end"])
    bursts[direction] = res          # choose one burst id (same track/swath) covering the AOI
# build a small-baseline network (pairs within max_temporal_baseline_days)
hyp3 = sdk.HyP3()                    # uses Earthdata credentials
jobs = sdk.Batch()
for ref, sec in pairs_asc:           # pairs built from the chosen burst stack
    jobs += hyp3.submit_insar_isce_burst_job(ref, sec, name="alger3d_asc",
                                             looks=s1["looks"], apply_water_mask=True)
# same for descending; then:
jobs = hyp3.watch(jobs)              # blocks and polls until done (notebook stays unattended)
jobs.download_files(str(cfg.path("raw", "sentinel1", "hyp3", "x").parent))
```
Check the current HyP3 SDK for burst job names, allowed `looks`, and your processing
credits; prefer one burst per geometry over the AOI. Register products (version = job ids).
Note the Sentinel-1B gap (from Dec 2021) and include Sentinel-1C acquisitions where available.

**09b — `09b_insar_mintpy_decompose.ipynb`**

1. MintPy SBAS per geometry using its HyP3 loader (`config/mintpy/*.cfg`, processor
   `hyp3`), reference point on stable ground chosen by coherence and away from slopes;
   outputs: `velocity.h5`, `geometryGeo.h5` (incidence, azimuth), temporal coherence.
2. Resample both velocities to a common UTM grid; mask by coherence.
3. `decompose_up_east` → `v_up`, `v_east` rasters (COG), with propagated σ.
4. Link to buildings: median `v_up`, `v_east`, `n_insar_pts` inside footprint + 5 m buffer;
   and to slope units (slope class × district).
5. Significance: |v| > 2σ of the stable-area distribution → `flag_moving`.
6. **Exploratory only:** height of high-coherence points vs `z_base` / `z_roof` — reported as
   a scatterer-position analysis, not as building height (double bounce dominates at C-band).
7. Geometry note: ascending looks ≈ east (east-facing slopes stretched, shadow only if very
   steep); descending looks ≈ west (east/north-east-facing slopes foreshortened, layover
   possible). Map layover/shadow masks from the geometry files and exclude them.

**G5:** share of buildings with valid points in both geometries.
**Registry:** `p9.<district>.v_up_median`, `.share_moving`, `p9.n_pairs.asc/desc`.

---

### P10 — Track C: VHR stereo (T2 → T1)

Runs when VHR stereo is available (G4).

1. Register imagery (TPM/provider licence) under `00_raw/vhr/` — never copied out.
2. **CARS** on a Linux worker (Docker image or pip), config in `config/cars/`
   (start from the official tutorial; RPC geomodels from the delivery) → DSM 0.5 m.
3. **Bulldozer** → DTM (check current CLI/config; tune maximum object size so large blocks
   are removed and terrain breaks kept).
4. Co-register VHR DSM to GLO-30 on stable ground (Nuth & Kääb via xDEM/demcompare); check
   against ICESat-2 ground photons.
5. `h_vhr` with the same eroded-core roof logic; validate `h_vhr` against street-level refs
   and ICESat-2 (**is VHR a reliable reference?**).
6. Use `h_vhr` as the **dense reference**: re-run P6b diagnostics with n = most buildings →
   full RQ1 model; add `h_vhr` to ensemble v3.

**Registry:** `p10.coreg.shift_m`, `p10.h_vhr_vs_ref.*`, `p10.diag.*`.

---

### P11 — `11_package_report.ipynb` (T1)

1. `make all` on a clean clone with the lock file; fix drift.
2. Build `_open` and `_research` export variants; attribution check.
3. Render `reports/final_report.md` from `templates/report.md.j2` with the registry;
   `make check` must pass.
4. README, data dictionary, CHANGELOG; tag `v1.0`; optional Zenodo DOI.

Template excerpt:

```jinja
In the Casbah, the ensemble MAE is {{ reg["p6.casbah.h_ens.mae"].value }} m
(95 % CI {{ reg["p6.casbah.h_ens.mae_ci_lo"].value }}–{{ reg["p6.casbah.h_ens.mae_ci_hi"].value }} m,
n = {{ reg["p6.casbah.h_ens.n"].value }}).
```

---

## 8. Data dictionary (core table)

| Column | Unit | Datum | Description |
|---|---|---|---|
| `bid` | — | — | Overture GERS id |
| `district` | — | — | bab_el_oued / casbah / telemly |
| `area_m2`, `compactness` | m², — | 32631 | size, iso-perimetric quotient |
| `shared_wall_ratio`, `w_gap`, `hw_ratio` | —, m, — | — | party walls, gap width proxy, canyon ratio |
| `z_base`, `z_min`, `z_max`, `z_ground_centroid` | m | EGM2008 | terrain under building |
| `ground_range`, `slope_deg` | m, ° | — | slope exposure |
| `h_ob25d`, `h_gba`, `h_glo_nd`, `h_osm`, `h_vhr` | m | above ground | per-source heights |
| `h_ref`, `h_ref_unc`, `confidence`, `split` | m | above ground | remote reference |
| `h_ens`, `h_sd`, `n_src` | m | above ground | ensemble |
| `z_roof` | m | EGM2008 | absolute roof |
| `render_h` | m | — | MapLibre height (roof − centroid terrain) |
| `v_up`, `v_east`, `n_insar_pts` | mm/yr | — | deformation |
| `flag_*` | bool | — | QA flags (§4) |

---

## 9. Runbook

```bash
make env && conda activate alger3d && make test
make p0
make p1                       # downloads (deliberate)
make p2 p3 p4 p5
# 06a: run notebook, then do the online photo review, save reference_sample.csv
make p5 p6                    # re-run P5 tuning once refs exist, then validation
make p7 p8
# Track B: run 09a once (cloud jobs), then:
make p9
# Track C when data arrives:
make p10 p6                   # dense-reference diagnostics
make report check
```

Phase log template (`docs/phase_log.md`):

```
## P<N> — <name> — <date>
- Inputs (manifest rows):
- Parameters changed vs config (ADR link):
- Registry keys written:
- QA results:
- Problems / decisions:
- Next:
```

---

## 10. Pitfalls checklist

1. Ellipsoid vs geoid (ICESat-2, Cesium) — convert, test the grid.
2. Roof from `DTM + h`, never `z_base + h`.
3. MapLibre: same DEM for terrain tiles and `render_h`; base 0 (basement), never negative
   bases; check `flag_basement_exceeded`.
4. No spline-upsampled 30 m DEMs as fine terrain.
5. Tune on `tune`, report on `test`.
6. `hw_ratio` for diagnostics from the reference height (no circularity).
7. Street-level coverage bias — measure and report it.
8. C-band scatterer heights ≠ building heights.
9. Licence leakage (FABDEM, VHR) into `_open` outputs.
10. Google Earth never enters the manifest.
11. No hand-typed numbers: registry + template + `make check`.
12. Notebooks never wait for a human except 06a review; cloud jobs are polled in code.
