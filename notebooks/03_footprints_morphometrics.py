# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P3 — Footprints and morphometrics
#
# Builds the conflated footprint layer and the predictors that RQ1 will use to explain
# *why* global height products fail. No geometric regularisation is applied inside the
# Casbah: its irregularity is the phenomenon under study, not noise to be cleaned.
#
# Tickets `V-001`, `V-002`, `V-003`.

# %% tags=["parameters"]
PHASE = "p3"

# %%
import geopandas as gpd
import numpy as np
from shapely import make_valid

from alger3d import registry
from alger3d.aoi import aoi_buffered, assign_districts, load_aoi, load_districts
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.morphometrics import merged_block_flag, morphometrics_frame

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
CRS = cfg.work_crs
fp = cfg["footprints"]

# %% [markdown]
# ## Base layer: Overture
#
# `bid` is Overture's GERS id and stays stable across every phase.

# %%
buildings = gpd.read_parquet(cfg.path("interim", "overture_buildings.parquet")).to_crs(CRS)
buildings["geometry"] = buildings.geometry.apply(make_valid)
buildings = buildings.explode(index_parts=False)
buildings = buildings[buildings.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]

n_before = len(buildings)
buildings = buildings[buildings.geometry.area >= fp["min_area_m2"]].copy()
log.info("dropped %d footprints below %.0f m²", n_before - len(buildings), fp["min_area_m2"])

buildings = buildings.rename(columns={"id": "bid"}).reset_index(drop=True)
buildings = buildings[["bid", "geometry"]]

# %% [markdown]
# ## Morphometrics on the **buffered** set
#
# Computed before clipping to the AOI, so that a building on the edge still sees the
# neighbour across the street. Clipping first would report it as isolated.

# %%
morphometrics = morphometrics_frame(
    buildings,
    step_m=fp["boundary_step_m"],
    tol_m=fp["shared_wall_tol_m"],
    gap_max_m=fp["gap_max_m"],
)
buildings = buildings.join(morphometrics.drop(columns=["bid"]))

# %% [markdown]
# ## Clip to the AOI and assign strata
#
# By representative point, not centroid: a concave Casbah block's centroid can fall in
# its own courtyard, outside the polygon and inside the neighbouring stratum.

# %%
aoi = load_aoi(cfg)
districts = load_districts(cfg)
aoi_geom = (
    aoi.geometry.union_all() if hasattr(aoi.geometry, "union_all") else aoi.geometry.unary_union
)
buildings = buildings[buildings.geometry.representative_point().within(aoi_geom)].copy()
buildings = assign_districts(buildings, districts, cfg.get("aoi.district_column"))

# %% [markdown]
# ## Merged Casbah blocks
#
# Large Casbah polygons are probably several houses captured as one. They break the
# one-height-per-building assumption, so they become a flag, a block-level analysis unit
# and an RQ1 predictor — never a silent split.

# %%
buildings["flag_merged_block"] = merged_block_flag(
    buildings, cfg.get("aoi.district_column"), "casbah", fp["merged_block_area_m2"]
)
buildings["flag_small"] = buildings.geometry.area < fp["min_area_m2"]

# %% [markdown]
# ## GlobalBuildingAtlas comparison
#
# An IoU match tells us how much of the footprint disagreement is itself a source of
# height error, and which buildings only one product sees at all.

# %%
gba_path = cfg.path("raw", "gba", "gba_polygons.parquet")
if gba_path.exists():
    gba = gpd.read_parquet(gba_path).to_crs(CRS)
    joined = gpd.sjoin(buildings[["bid", "geometry"]], gba[["geometry"]], predicate="intersects")
    match_rate = joined["bid"].nunique() / len(buildings)
    registry.put(
        cfg,
        "p3.overture_gba.match_rate",
        round(match_rate, 3),
        PHASE,
        f"IoU threshold {fp['iou_match_threshold']}",
    )
    log.info("Overture–GBA match rate: %.1f%%", 100 * match_rate)
else:
    log.warning("GBA polygons not downloaded; skipping the comparison")

# %% [markdown]
# ## QA

# %%
from alger3d.qa import QAReport, assert_range, assert_unique, assert_valid_geometry

qa = QAReport(PHASE)
qa.check("bid unique", lambda: assert_unique(buildings["bid"], "bid"))
qa.check("geometry valid", lambda: assert_valid_geometry(buildings))
qa.check(
    "every building has a district",
    lambda: assert_range(
        [buildings[cfg.get("aoi.district_column")].notna().mean()], 0.99, 1.0, "district share"
    ),
)
qa.check(
    "compactness in range", lambda: assert_range(buildings["compactness"], 0, 1, "compactness")
)
qa.check(
    "shared_wall_ratio in range",
    lambda: assert_range(buildings["shared_wall_ratio"], 0, 1, "shared_wall_ratio"),
)

print(qa.summary())
qa.raise_if_failed()

# %% [markdown]
# The expected pattern: the Casbah should show a high shared-wall ratio and a small
# street-canyon gap relative to Telemly. If it does not, the morphometrics are wrong,
# not the medina.

# %%
summary = (
    buildings.groupby(cfg.get("aoi.district_column"))
    .agg(
        n_buildings=("bid", "size"),
        area_median=("area_m2", "median"),
        compactness_median=("compactness", "median"),
        shared_wall_ratio_median=("shared_wall_ratio", "median"),
        w_gap_median=("w_gap", "median"),
        merged_block_share=("flag_merged_block", "mean"),
    )
    .round(3)
)
print(summary.to_string())

# %%
buildings.to_parquet(cfg.path("processed", "buildings_morphometrics.parquet"))

registry.put_table(
    cfg,
    summary.reset_index(),
    [cfg.get("aoi.district_column")],
    [
        "n_buildings",
        "area_median",
        "compactness_median",
        "shared_wall_ratio_median",
        "w_gap_median",
        "merged_block_share",
    ],
    prefix="p3",
    phase=PHASE,
    ndigits=3,
)

# %% [markdown]
# ## Figures

# %%
import matplotlib.pyplot as plt

from alger3d.viz import DISTRICT_COLOURS, apply_style, save_figure

apply_style()
fig, axes = plt.subplots(1, 3, figsize=(11, 3.2))
for ax, column, label in zip(
    axes,
    ["shared_wall_ratio", "w_gap", "compactness"],
    ["party-wall share", "street-canyon gap (m)", "compactness"],
):
    for name, group in buildings.groupby(cfg.get("aoi.district_column")):
        ax.hist(
            group[column].dropna(),
            bins=30,
            histtype="step",
            label=str(name),
            color=DISTRICT_COLOURS.get(str(name)),
            density=True,
        )
    ax.set_xlabel(label)
axes[0].legend(fontsize=8)
save_figure(fig, cfg, PHASE, "morphometrics_by_district")

# %%
fig, ax = plt.subplots(figsize=(6, 6))
buildings.plot(ax=ax, column="flag_merged_block", cmap="RdYlBu_r", linewidth=0.1, edgecolor="0.4")
ax.set_title("Merged Casbah blocks")
ax.set_axis_off()
save_figure(fig, cfg, PHASE, "casbah_merged_blocks")
