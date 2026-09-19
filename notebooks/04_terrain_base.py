# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P4 — Terrain base and ground range
#
# On a 25 % slope a 20 m footprint spans 5 m of ground, so "the ground elevation of a
# building" is a choice. This phase makes that choice explicit and measures what it
# costs, for both the research (FABDEM) and open (GLO-30) terrain variants.
#
# Tickets `T-001`, `T-002`.

# %% tags=["parameters"]
PHASE = "p4"
VARIANT = "research"  # research = FABDEM (non-commercial); open = GLO-30 (a DSM)

# %%
import geopandas as gpd
import numpy as np

from alger3d import registry
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import open_raster, sample_points
from alger3d.terrain import base_attributes, basement_exceeded, slope_aspect

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE, extra={"variant": VARIANT})
CRS = cfg.work_crs

DTM_NAME = {"research": "dtm_fabdem", "open": "dsm_glo30"}[VARIANT]
dtm = open_raster(cfg.path("interim", f"{DTM_NAME}.tif"))
buildings = gpd.read_parquet(cfg.path("processed", "buildings_morphometrics.parquet")).to_crs(CRS)
log.info("%d buildings against %s", len(buildings), DTM_NAME)

# %% [markdown]
# ## Base, extremes and centroid ground
#
# `z_base` is the 5th percentile of terrain along the densified boundary — the downhill
# façade foot. A quantile rather than the minimum, so one bad DEM pixel cannot define
# the building's base.

# %%
attributes = base_attributes(
    buildings,
    dtm,
    step_m=cfg.get("heights.boundary_step_m"),
    q=cfg.get("heights.quantile_base"),
)
buildings = buildings.join(attributes.to_frame(index=buildings.index))

# %% [markdown]
# ## Slope, at the DEM's native resolution

# %%
slope, aspect = slope_aspect(dtm)
centroids = buildings.geometry.centroid
buildings["slope_deg"] = sample_points(slope, centroids.x.to_numpy(), centroids.y.to_numpy())
buildings["aspect_deg"] = sample_points(aspect, centroids.x.to_numpy(), centroids.y.to_numpy())

# %% [markdown]
# ## Buildings MapLibre cannot render correctly
#
# With `fill-extrusion-base: 0` the renderer extrudes from 10 m below terrain at the
# centroid. Where the ground falls further than that across a footprint, the viewer
# shows a gap under the downhill façade. These are listed, styled distinctly and
# reported — the CityJSON model stays exact for them (ADR-0005).

# %%
buildings["flag_basement_exceeded"] = basement_exceeded(
    buildings["z_ground_centroid"].to_numpy(),
    buildings["z_min"].to_numpy(),
    cfg.get("render.maplibre_basement_m"),
)
log.info(
    "%d buildings exceed the %.0f m basement",
    int(buildings["flag_basement_exceeded"].sum()),
    cfg.get("render.maplibre_basement_m"),
)

# %% [markdown]
# ## QA

# %%
from alger3d.qa import QAReport, assert_finite_share, assert_range

below_centroid = (buildings["z_base"] <= buildings["z_ground_centroid"] + 0.01).mean()

qa = QAReport(PHASE)
qa.check(
    "z_base finite everywhere", lambda: assert_finite_share(buildings["z_base"], 1.0, "z_base")
)
qa.check(
    "z_base at or below centroid ground",
    lambda: assert_range([below_centroid], 0.99, 1.0, "share with z_base <= z_ground_centroid"),
)
qa.check(
    "ground_range non-negative",
    lambda: assert_range(buildings["ground_range"], 0, 200, "ground_range"),
)
qa.check("slope plausible", lambda: assert_range(buildings["slope_deg"], 0, 80, "slope_deg"))

print(qa.summary())
qa.raise_if_failed()

# %%
summary = (
    buildings.groupby(cfg.get("aoi.district_column"))
    .agg(
        ground_range_median=("ground_range", "median"),
        slope_deg_median=("slope_deg", "median"),
        basement_exceeded_share=("flag_basement_exceeded", "mean"),
    )
    .round(3)
)
print(summary.to_string())

buildings.to_parquet(cfg.path("processed", f"buildings_terrain_{VARIANT}.parquet"))
registry.put_table(
    cfg,
    summary.reset_index(),
    [cfg.get("aoi.district_column")],
    ["ground_range_median", "slope_deg_median", "basement_exceeded_share"],
    prefix="p4",
    phase=PHASE,
    ndigits=3,
)
