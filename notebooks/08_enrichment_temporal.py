# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P8 — Enrichment and the temporal layer
#
# Roof tint from Sentinel-2, hillshade styling, and height change between the 2016 and
# 2023 Google mosaics. Changes below one storey are noise and are labelled as such —
# the effective resolution of the source is about 4 m.
#
# Ticket `M-002`.

# %% tags=["parameters"]
PHASE = "p8"
VARIANT = "research"
YEARS = (2016, 2023)

# %%
import geopandas as gpd
import numpy as np

from alger3d import registry
from alger3d.config import load_config
from alger3d.heights import absolute_roof_raster, clip_height, robust_core, zonal
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import open_raster

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
H = cfg["heights"]

buildings = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))
dtm = open_raster(cfg.path("interim", "dtm_fabdem.tif"))
cores = robust_core(buildings, registry.get(cfg, "p5.chosen.erode_m", 1.0), H["min_core_area_m2"])

# %% [markdown]
# ## Roof tint from the Sentinel-2 composite

# %%
s2 = open_raster(cfg.path("interim", "s2_composite.tif"))
for index, band in enumerate(["red", "green", "blue"], start=1):
    layer = s2.sel(band=index) if "band" in s2.dims else s2
    stats = zonal(layer, cores, ["median"], id_col="bid")
    buildings[f"roof_{band}"] = (
        stats.set_index("bid").iloc[:, 0].reindex(buildings["bid"]).to_numpy()
    )

channels = buildings[["roof_red", "roof_green", "roof_blue"]].to_numpy(dtype=float)
scaled = np.clip(channels / np.nanpercentile(channels, 98) * 255, 0, 255)
buildings["roof_hex"] = [
    "#{:02x}{:02x}{:02x}".format(*row.astype(int)) if np.isfinite(row).all() else "#999999"
    for row in scaled
]

# %% [markdown]
# ## Height change, 2016 to 2023
#
# The same extraction as P5, applied to the earlier mosaic, so any bias in the method
# cancels in the difference.

# %%
threshold = registry.get(cfg, "p5.chosen.presence_threshold", 0.5)


def height_for_year(year: int) -> np.ndarray:
    raster = open_raster(cfg.path("interim", f"ob25d_{year}.tif"))
    height_band = raster.sel(band=2) if "band" in raster.dims else raster
    presence = raster.sel(band=1) if "band" in raster.dims else None
    masked = height_band if presence is None else height_band.where(presence >= threshold)
    z_abs = absolute_roof_raster(masked, dtm)
    stats = zonal(z_abs, cores, [f"quantile(q={H['quantile_roof']})"], id_col="bid")
    z_roof = stats.set_index("bid").iloc[:, 0].reindex(buildings["bid"]).to_numpy()
    return clip_height(
        z_roof - buildings["z_base"].to_numpy(), H["min_height_m"], H["max_height_m"]
    )


early, late = (height_for_year(year) for year in YEARS)
buildings[f"h_ob25d_{YEARS[0]}"] = early
buildings["dh_2016_2023"] = late - early

storey = H["floor_height_m"]
buildings["flag_growth"] = buildings["dh_2016_2023"] > storey
buildings["flag_new"] = np.isnan(early) & np.isfinite(late)
log.info("changes below %.1f m are within the noise of a ~4 m effective resolution source", storey)

# %%
summary = (
    buildings.groupby(cfg.get("aoi.district_column"))
    .agg(
        growth_share=("flag_growth", "mean"),
        new_share=("flag_new", "mean"),
        dh_median=("dh_2016_2023", "median"),
    )
    .round(3)
)
print(summary.to_string())

buildings.to_parquet(cfg.path("processed", f"buildings_enriched_{VARIANT}.parquet"))
registry.put_table(
    cfg,
    summary.reset_index(),
    [cfg.get("aoi.district_column")],
    ["growth_share", "new_share", "dh_median"],
    prefix="p8",
    phase=PHASE,
    ndigits=3,
    note=f"change below {storey} m is treated as noise",
)
