# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P2 — Harmonisation
#
# Everything into `EPSG:32631` and EGM2008, clipped to the buffered AOI. The datum
# sanity check at the end is the one that catches a 40 m mistake before it propagates.
#
# Ticket `H-001`.

# %% tags=["parameters"]
PHASE = "p2"

# %%
from alger3d import registry
from alger3d.aoi import aoi_buffered
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import clip_to, open_raster, write_cog

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
CRS = cfg.work_crs
buffered = aoi_buffered(cfg)

# %% [markdown]
# ## Rasters
#
# Reprojected and clipped at their native resolution. No 30 m DEM is upsampled onto a
# fine grid — `resample_match` refuses that outright, because smooth invented slope is
# indistinguishable from real slope once it is in the data.

# %%
RASTERS = {
    "dsm_glo30": cfg.path("raw", "glo30", f"{cfg.get('sources.glo30.tile')}.tif"),
    "dtm_fabdem": cfg.path("raw", "fabdem", cfg.get("sources.fabdem.tile")),
    "s2_composite": cfg.path("raw", "sentinel2", "s2_summer_median.tif"),
    **{
        f"ob25d_{year}": cfg.path("raw", "google_25d", f"ob25d_{year}_1m.tif")
        for year in cfg.get("sources.google_25d.years")
    },
}

harmonised = {}
for name, source in RASTERS.items():
    if not source.exists():
        log.warning("%s not downloaded; skipping", name)
        continue
    clipped = clip_to(open_raster(source), buffered, target_crs=CRS)
    out = write_cog(clipped, cfg.path("interim", f"{name}.tif"))
    harmonised[name] = clipped
    log.info("%-14s → %s  %s", name, out.name, clipped.shape)

# %% [markdown]
# ## Vectors

# %%
import geopandas as gpd

VECTORS = {
    "overture_buildings": cfg.path("raw", "overture", "buildings.parquet"),
}
for name, source in VECTORS.items():
    gdf = gpd.read_parquet(source) if source.suffix == ".parquet" else gpd.read_file(source)
    clipped = gpd.clip(gdf.to_crs(CRS), buffered)
    clipped.to_parquet(cfg.path("interim", f"{name}.parquet"))
    log.info("%-20s %d features", name, len(clipped))

# %% [markdown]
# ## Datum sanity check
#
# GLO-30 is a **DSM** and FABDEM a **DTM**, both EGM2008. Their difference should be
# near zero on open ground and positive over buildings. An offset of tens of metres
# anywhere means one of them is ellipsoidal, and the phase must stop rather than
# continue with a 40 m error baked in.

# %%
import numpy as np

from alger3d.raster import resample_match

glo30 = harmonised["dsm_glo30"]
fabdem = resample_match(harmonised["dtm_fabdem"], glo30)
difference = (glo30 - fabdem).values

buildings = gpd.read_parquet(cfg.path("interim", "overture_buildings.parquet"))
built_mask = np.zeros(difference.shape, dtype=bool)  # rasterise footprints onto the grid
from rasterio.features import geometry_mask

built_mask = ~geometry_mask(
    buildings.geometry,
    out_shape=difference.shape,
    transform=glo30.rio.transform(),
    invert=False,
)

open_ground_median = float(np.nanmedian(difference[~built_mask]))
built_median = float(np.nanmedian(difference[built_mask]))
log.info("GLO-30 − FABDEM: open ground %.2f m, built %.2f m", open_ground_median, built_median)

registry.put(
    cfg,
    "p2.glo30_minus_fabdem.open_ground_median",
    round(open_ground_median, 2),
    PHASE,
    "near zero confirms a shared datum",
)
registry.put(
    cfg,
    "p2.glo30_minus_fabdem.built_median",
    round(built_median, 2),
    PHASE,
    "positive: GLO-30 is a DSM and sits on the roofs",
)

# %% [markdown]
# ## QA

# %%
from alger3d.qa import QAReport, assert_range

qa = QAReport(PHASE)
qa.check(
    "shared vertical datum",
    lambda: assert_range([open_ground_median], -5, 5, "GLO30 − FABDEM on open ground"),
)
qa.check(
    "GLO-30 sits above FABDEM on built ground",
    lambda: assert_range([built_median], 0, 60, "GLO30 − FABDEM on buildings"),
)

print(qa.summary())
qa.raise_if_failed()
