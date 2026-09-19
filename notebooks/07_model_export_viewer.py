# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P7 — LoD1 model, tiles and viewer
#
# Two products with different jobs:
#
# - **CityJSON is authoritative.** Absolute `z_base` to `z_roof` in EGM2008, with
#   Ground/Wall/Roof semantics. This stays correct even for buildings the viewer cannot
#   draw properly.
# - **The viewer is derived.** `render_h` exists only to make MapLibre agree with the
#   authoritative model, and is never used in analysis (ADR-0005).
#
# The terrain tiles must come from the **same DEM** that produced `z_ground_centroid`,
# or every building floats by the difference between the two.
#
# Ticket `M-001`.

# %% tags=["parameters"]
PHASE = "p7"
VARIANT = "research"

# %%
import geopandas as gpd

from alger3d import registry
from alger3d.config import load_config
from alger3d.export import check_variant, to_cityjson, to_geojson, to_pmtiles, web_attributes
from alger3d.logging_utils import get_logger, write_run_metadata

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE, extra={"variant": VARIANT})

buildings = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))
exportable = buildings[buildings["h_ens"].notna()].copy()
log.info("%d of %d buildings have a height", len(exportable), len(buildings))

# %% [markdown]
# ## Licence gate
#
# The `_open` variant may not carry FABDEM- or VHR-derived columns. `check_variant`
# refuses rather than trusting the operator to remember (risk R4).

from alger3d.export import SOURCE_LICENCE_CLASS

if VARIANT == "open":
    exportable = exportable.drop(columns=[c for c in ["h_glo_nd"] if c in exportable.columns])
    open_map = dict(SOURCE_LICENCE_CLASS, z_base="open", z_roof="open")
    check_variant(exportable, cfg, VARIANT, licence_map=open_map)
else:
    check_variant(exportable, cfg, VARIANT)
log.info("licence check passed for the %s variant", VARIANT)

# %% [markdown]
# ## CityJSON — the authoritative model

# %%
city_path = to_cityjson(
    exportable,
    cfg.path("outputs", "model", f"alger3d_lod1_{VARIANT}.city.json"),
    cfg,
    attributes=(
        "district",
        "h_ens",
        "h_sd",
        "n_src",
        "area_m2",
        "compactness",
        "shared_wall_ratio",
        "w_gap",
        "slope_deg",
        "ground_range",
        "flag_merged_block",
        "flag_basement_exceeded",
    ),
)
log.info("CityJSON: %s", city_path)

# %% [markdown]
# Validate with `cjio`. A model that does not validate is not a deliverable.

# %%
import subprocess

validation = subprocess.run(
    ["cjio", str(city_path), "validate"], capture_output=True, text=True, check=False
)
print(validation.stdout or validation.stderr)
registry.put(cfg, "p7.cityjson.valid", validation.returncode == 0, PHASE)

# %% [markdown]
# ## Web tiles

# %%
web = web_attributes(exportable)
geojson_path = to_geojson(web, cfg.path("outputs", "web", "buildings.geojson"), cfg)
pmtiles_path = to_pmtiles(geojson_path, cfg.path("outputs", "web", "buildings.pmtiles"))
log.info("tiles: %s", pmtiles_path)

registry.put(cfg, "p7.n_buildings_exported", len(exportable), PHASE)
registry.put(
    cfg,
    "p7.n_basement_exceeded",
    int(exportable["flag_basement_exceeded"].sum()),
    PHASE,
    "render with a gap under the downhill façade; exact in CityJSON",
)

# %% [markdown]
# ## Terrain tiles — from the same DEM as `z_ground_centroid`

# %%
dem = cfg.path("interim", "dtm_fabdem.tif" if VARIANT == "research" else "dsm_glo30.tif")
web_dem = cfg.path("outputs", "web", "terrain_3857.tif")
subprocess.run(
    [
        "gdalwarp",
        "-t_srs",
        cfg.get("crs.web"),
        "-r",
        "bilinear",
        "-overwrite",
        str(dem),
        str(web_dem),
    ],
    check=True,
)
subprocess.run(
    [
        "rio",
        "rgbify",
        "-b",
        "-10000",
        "-i",
        "0.1",
        "--min-z",
        "11",
        "--max-z",
        "15",
        str(web_dem),
        str(cfg.path("outputs", "web", "terrain.mbtiles")),
    ],
    check=True,
)
subprocess.run(
    [
        "pmtiles",
        "convert",
        str(cfg.path("outputs", "web", "terrain.mbtiles")),
        str(cfg.path("outputs", "web", "terrain.pmtiles")),
    ],
    check=True,
)

# %% [markdown]
# ## Viewer style
#
# `fill-extrusion-base: 0` keeps MapLibre's own 10 m basement. A negative base would be
# clamped to 0 and the correction would silently vanish.

# %%
import json

style = {
    "version": 8,
    "sources": {
        "terrain": {
            "type": "raster-dem",
            "url": "pmtiles://terrain.pmtiles",
            "encoding": "mapbox",
            "tileSize": 512,
        },
        "buildings": {"type": "vector", "url": "pmtiles://buildings.pmtiles"},
    },
    "terrain": {"source": "terrain", "exaggeration": 1.0},
    "layers": [
        {"id": "hillshade", "type": "hillshade", "source": "terrain"},
        {
            "id": "buildings-3d",
            "type": "fill-extrusion",
            "source": "buildings",
            "source-layer": "buildings",
            "paint": {
                "fill-extrusion-height": ["get", "render_h"],
                "fill-extrusion-base": 0,
                "fill-extrusion-opacity": 0.92,
                "fill-extrusion-color": [
                    "interpolate",
                    ["linear"],
                    ["get", "h_ens"],
                    3,
                    "#fde725",
                    10,
                    "#5ec962",
                    20,
                    "#21918c",
                    35,
                    "#3b528b",
                    60,
                    "#440154",
                ],
            },
        },
        {
            "id": "buildings-flagged",
            "type": "line",
            "source": "buildings",
            "source-layer": "buildings",
            "filter": ["==", ["get", "flag_basement_exceeded"], True],
            "paint": {"line-color": "#e53935", "line-width": 1.5},
        },
    ],
}
cfg.path("outputs", "web", "style.json").write_text(json.dumps(style, indent=2), encoding="utf-8")

# %% [markdown]
# ## Visual checklist
#
# Screenshots of the ten steepest buildings, ten Casbah blocks, ten at random and every
# flagged building. A model that passes every numeric QA check can still be visibly
# wrong, and this is the only step that catches that.

# %%
checklist = {
    "steepest": exportable.nlargest(10, "ground_range")["bid"].tolist(),
    "casbah_blocks": exportable[exportable["flag_merged_block"]].head(10)["bid"].tolist(),
    "random": exportable.sample(10, random_state=cfg.seed)["bid"].tolist(),
    "basement_exceeded": exportable[exportable["flag_basement_exceeded"]]["bid"].tolist(),
}
cfg.path("outputs", "tables", "p7_visual_checklist.json").write_text(
    json.dumps(checklist, indent=2), encoding="utf-8"
)
print(json.dumps({k: len(v) for k, v in checklist.items()}, indent=2))

# %% [markdown]
# Serve with `python -m http.server` from `data/03_outputs/web/`, then walk the
# checklist and save screenshots to `reports/figures/p7/`.
