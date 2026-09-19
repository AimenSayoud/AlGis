# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P5 — Per-source heights and the ensemble
#
# Two rules decide whether this phase produces heights or nonsense:
#
# 1. The roof comes from `DTM + h`, **never** `z_base + h`. Height rasters give height
#    above ground *per pixel*; adding them to one building-wide base smears the terrain
#    slope into the roof surface.
# 2. Roof statistics are taken over an **eroded core**, because the outer metre of a
#    footprint straddles the façade where a 4 m-effective-resolution raster mixes roof
#    and street. The erosion distance is tuned, not guessed — and tuned on the `tune`
#    split only.
#
# Tickets `Q-001`, `Q-002`. Gate **G1**.

# %% tags=["parameters"]
PHASE = "p5"
VARIANT = "research"
YEAR = 2023

# %%
import geopandas as gpd
import numpy as np
import pandas as pd

from alger3d import registry
from alger3d.config import load_config
from alger3d.heights import (
    absolute_roof_raster,
    clip_height,
    ensemble,
    height_from_levels,
    render_height_maplibre,
    robust_core,
    zonal,
)
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import open_raster
from alger3d.validation import metrics, split_reference

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE, extra={"variant": VARIANT, "year": YEAR})
CRS = cfg.work_crs
H = cfg["heights"]

buildings = gpd.read_parquet(cfg.path("processed", f"buildings_terrain_{VARIANT}.parquet")).to_crs(
    CRS
)
dtm = open_raster(cfg.path("interim", "dtm_fabdem.tif"))

# %% [markdown]
# ## The reference split, before anything is tuned
#
# Loaded first so there is no opportunity to look at held-out data while choosing
# parameters. If P6a has not run yet, defaults are used and this phase is re-run after.

# %%
reference_path = cfg.path("raw", "reference", "reference_sample.csv")
have_reference = reference_path.exists()
if have_reference:
    reference = split_reference(
        pd.read_csv(reference_path),
        tune_fraction=cfg.get("validation.tune_fraction"),
        seed=cfg.seed,
        stratify_by=cfg.get("aoi.district_column"),
    )
    tune = reference[reference["split"] == "tune"]
    log.info(
        "%d reference buildings: %d tune, %d test",
        len(reference),
        len(tune),
        len(reference) - len(tune),
    )
else:
    log.warning("no reference sample yet — using default parameters; re-run P5 after P6a")

# %% [markdown]
# ## Google Open Buildings 2.5D
#
# Grid-search the presence threshold against the erosion distance, scoring on the
# `tune` split. The whole grid goes to the registry: a reader must be able to see how
# sensitive the result is to the choice, not just which choice was made.

# %%
raster = open_raster(cfg.path("interim", f"ob25d_{YEAR}.tif"))
height_band = raster.sel(band=2) if "band" in raster.dims else raster
presence_band = raster.sel(band=1) if "band" in raster.dims else None


def heights_for(threshold: float, erode_m: float) -> pd.Series:
    """Per-building height for one (presence threshold, erosion) combination."""
    masked = height_band if presence_band is None else height_band.where(presence_band >= threshold)
    z_abs = absolute_roof_raster(masked, dtm)
    cores = robust_core(buildings, erode_m, H["min_core_area_m2"])
    stats = zonal(z_abs, cores, [f"quantile(q={H['quantile_roof']})"], id_col="bid")
    z_roof = stats.set_index("bid").iloc[:, 0].reindex(buildings["bid"]).to_numpy()
    return pd.Series(
        clip_height(z_roof - buildings["z_base"].to_numpy(), H["min_height_m"], H["max_height_m"]),
        index=buildings.index,
    )


grid = []
for threshold in cfg.get("sources.google_25d.presence_thresholds"):
    for erode_m in H["erosion_candidates_m"]:
        candidate = heights_for(threshold, erode_m)
        score = float("nan")
        if have_reference:
            merged = buildings[["bid"]].assign(h=candidate).merge(tune, on="bid")
            score = metrics(merged["h"], merged["h_ref"])["mae"]
        grid.append({"presence_threshold": threshold, "erode_m": erode_m, "tune_mae": score})
        log.info("presence %.1f, erode %.1f m → tune MAE %s", threshold, erode_m, round(score, 3))

grid = pd.DataFrame(grid)

# %%
if have_reference and grid["tune_mae"].notna().any():
    best = grid.loc[grid["tune_mae"].idxmin()]
else:
    best = pd.Series({"presence_threshold": 0.5, "erode_m": 1.0, "tune_mae": float("nan")})
    log.warning("defaults chosen without a reference; revisit after P6a")

log.info("chosen: presence %.1f, erosion %.1f m", best["presence_threshold"], best["erode_m"])
buildings["h_ob25d"] = heights_for(best["presence_threshold"], best["erode_m"])

cores = robust_core(buildings, best["erode_m"], H["min_core_area_m2"])
buildings["flag_eroded_fallback"] = cores["flag_eroded_fallback"].to_numpy()

registry.put_table(
    cfg,
    grid,
    ["presence_threshold", "erode_m"],
    ["tune_mae"],
    prefix="p5.grid",
    phase=PHASE,
    ndigits=3,
    note="tuning split only",
)
registry.put(cfg, "p5.chosen.presence_threshold", float(best["presence_threshold"]), PHASE)
registry.put(cfg, "p5.chosen.erode_m", float(best["erode_m"]), PHASE)

# %% [markdown]
# ## GlobalBuildingAtlas — the same core-and-roof logic on a 3 m raster

# %%
gba_path = cfg.path("interim", "gba_height.tif")
if gba_path.exists():
    z_abs = absolute_roof_raster(open_raster(gba_path), dtm)
    stats = zonal(z_abs, cores, [f"quantile(q={H['quantile_roof']})"], id_col="bid")
    z_roof = stats.set_index("bid").iloc[:, 0].reindex(buildings["bid"]).to_numpy()
    buildings["h_gba"] = clip_height(
        z_roof - buildings["z_base"].to_numpy(), H["min_height_m"], H["max_height_m"]
    )
else:
    log.warning("GBA raster missing; h_gba will be NaN")
    buildings["h_gba"] = np.nan

# %% [markdown]
# ## GLO-30 nDSM
#
# GLO-30 minus FABDEM. Both are 30 m, so a footprint smaller than roughly one pixel
# gets a value dominated by its neighbours; those are flagged rather than trusted.

# %%
glo30 = open_raster(cfg.path("interim", "dsm_glo30.tif"))
ndsm = glo30 - dtm.rio.reproject_match(glo30)
stats = zonal(ndsm, cores, [f"quantile(q={H['quantile_roof']})"], id_col="bid")
buildings["h_glo_nd"] = clip_height(
    stats.set_index("bid").iloc[:, 0].reindex(buildings["bid"]).to_numpy(),
    H["min_height_m"],
    H["max_height_m"],
)
buildings["flag_low_support"] = buildings.geometry.area < H["low_support_area_m2"]

# %% [markdown]
# ## OSM levels
#
# Weak, but genuinely independent of every raster product — which is exactly what an
# ensemble needs.

# %%
if "levels_osm" not in buildings.columns:
    osm_path = cfg.path("raw", "osm", "overpass_buildings_streets.json")
    if osm_path.exists():
        import json

        from shapely.geometry import shape

        data = json.loads(osm_path.read_text(encoding="utf-8"))
        features = []
        for el in data.get("elements", []):
            tags = el.get("tags", {})
            if "building:levels" in tags and "geometry" in el:
                coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
                if len(coords) >= 3:
                    try:
                        poly = shape({"type": "Polygon", "coordinates": [coords]})
                        levels = float(tags["building:levels"])
                        features.append({"geometry": poly, "levels_osm": levels})
                    except Exception:
                        pass
        if features:
            osm_gdf = gpd.GeoDataFrame(features, crs="EPSG:4326").to_crs(CRS)
            joined = gpd.sjoin(buildings[["geometry"]], osm_gdf, how="left", predicate="intersects")
            joined = joined[~joined.index.duplicated(keep="first")]
            buildings["levels_osm"] = joined["levels_osm"].reindex(buildings.index).to_numpy()

if "levels_osm" in buildings.columns:
    buildings["h_osm"] = height_from_levels(
        buildings["levels_osm"].to_numpy(),
        H["floor_height_m"],
        H["ground_floor_extra_m"],
        H["parapet_m"],
    )
else:
    log.warning("no OSM levels joined; h_osm will be NaN")
    buildings["h_osm"] = np.nan

# %% [markdown]
# ## Ensemble v1 — median
#
# The median, not the mean: the expected medina failure mode is one product being
# wildly wrong while the others agree, and the mean would follow the outlier.

# %%
SOURCES = ["h_ob25d", "h_gba", "h_glo_nd", "h_osm"]
result = ensemble(buildings, SOURCES)
buildings["h_ens"] = result.h_ens
buildings["h_sd"] = result.h_sd
buildings["n_src"] = result.n_src
buildings["flag_disagree"] = buildings["h_sd"] > H["floor_height_m"]

buildings["z_roof"] = buildings["z_base"] + buildings["h_ens"]
buildings["render_h"] = render_height_maplibre(
    buildings["z_roof"].to_numpy(),
    buildings["z_ground_centroid"].to_numpy(),
    cfg.get("render.min_render_height_m"),
)

# %% [markdown]
# ## Gate G1 — do enough buildings have independent corroboration?

# %%
multi_source_share = float((buildings["n_src"] >= 2).mean())
target = cfg.get("gates.g1_min_multi_source_share")
log.info(
    "G1: %.1f%% of buildings have two or more sources (target %.0f%%)",
    100 * multi_source_share,
    100 * target,
)

registry.put(cfg, "p5.all.multi_source_share", round(multi_source_share, 4), PHASE, "gate G1")
registry.put(cfg, "gates.g1.target", target, PHASE)
registry.put(cfg, "gates.g1.passed", bool(multi_source_share >= target), PHASE)

# %% [markdown]
# ## QA

# %%
from alger3d.qa import QAReport, assert_range

qa = QAReport(PHASE)
for source in SOURCES + ["h_ens"]:
    qa.check(
        f"{source} in plausible range",
        lambda s=source: assert_range(buildings[s], H["min_height_m"], H["max_height_m"], s),
    )
qa.check(
    "z_roof above z_base",
    lambda: assert_range(
        (buildings["z_roof"] - buildings["z_base"]).dropna(),
        0,
        H["max_height_m"],
        "z_roof − z_base",
    ),
)
qa.check("render_h positive", lambda: assert_range(buildings["render_h"], 0, 300, "render_h"))

print(qa.summary())
qa.raise_if_failed()

# %%
completeness = (
    buildings.groupby(cfg.get("aoi.district_column"))
    .agg(
        n_buildings=("bid", "size"),
        h_ens_share=("h_ens", lambda s: float(s.notna().mean())),
        multi_source_share=("n_src", lambda s: float((s >= 2).mean())),
        h_sd_median=("h_sd", "median"),
    )
    .round(3)
)
print(completeness.to_string())

buildings.to_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))
registry.put_table(
    cfg,
    completeness.reset_index(),
    [cfg.get("aoi.district_column")],
    ["n_buildings", "h_ens_share", "multi_source_share", "h_sd_median"],
    prefix="p5",
    phase=PHASE,
    ndigits=3,
)

# %% [markdown]
# ## Figures

# %%
import matplotlib.pyplot as plt

from alger3d.viz import apply_style, save_figure

apply_style()
fig, ax = plt.subplots(figsize=(4.5, 3.2))
if grid["tune_mae"].notna().any():
    ax.plot(grid["erode_m"], grid["tune_mae"], marker="o")
    ax.set_xlabel("footprint erosion (m)")
    ax.set_ylabel("MAE on the tune split (m)")
else:
    ax.text(
        0.5,
        0.5,
        "No reference sample yet\n(defaults used)",
        ha="center",
        va="center",
        transform=ax.transAxes,
    )
    ax.set_xlabel("footprint erosion (m)")
save_figure(fig, cfg, PHASE, "erosion_sensitivity")

# %%
fig, ax = plt.subplots(figsize=(6, 6))
buildings.plot(ax=ax, column="h_ens", cmap="viridis", legend=True, linewidth=0)
ax.set_title("Ensemble height (m)")
ax.set_axis_off()
save_figure(fig, cfg, PHASE, "h_ens_map")
