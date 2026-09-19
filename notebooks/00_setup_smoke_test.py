# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P0 — Setup, AOI freeze and service smoke test
#
# Proves the environment can do everything the pipeline needs **before** a byte is
# downloaded. A failure here is cheap; the same failure discovered in P9 costs a week.
#
# Closes tickets `S-002`, `S-003`, `S-004`. Gate **G0**: do the key height sources
# actually return data for this area of interest?

# %% tags=["parameters"]
PHASE = "p0"

# %%
import os

from alger3d import registry
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, package_versions, write_run_metadata

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
CRS = cfg.work_crs

# %% [markdown]
# ## 1. Environment

# %%
for name, version in package_versions().items():
    log.info("%-14s %s", name, version)

# %%
from osgeo import gdal

assert gdal.GetDriverByName("COG") is not None, "GDAL has no COG driver; rebuild the environment"
log.info("GDAL %s with COG driver", gdal.__version__)

# %% [markdown]
# ## 2. The EGM2008 geoid grid
#
# Without it, every ICESat-2 height would be wrong by roughly 40 m over Algiers. The
# check is here, at the start, rather than where the error would surface (ADR-0001).

# %%
from alger3d.crs import geoid_grid_available, geoid_separation

assert geoid_grid_available(), (
    "PROJ has no EGM2008 grid. Install it with "
    "`conda install -c conda-forge proj-data`, or enable pyproj network grid access."
)
log.info("EGM2008 separation over Algiers: %.2f m", geoid_separation(3.06, 36.78))

# %% [markdown]
# ## 3. Service logins
#
# Every credential comes from `.env`; nothing is printed.

# %%
import ee

ee.Initialize(project=os.environ["GEE_PROJECT"])
log.info("Earth Engine initialised")

# %%
import earthaccess

earthaccess.login(strategy="environment")
log.info("NASA Earthdata authenticated")

# %%
import hyp3_sdk as sdk

hyp3 = sdk.HyP3()
log.info("HyP3 quota remaining: %s", hyp3.check_credits())

# %%
from alger3d.streetlevel import mapillary_images

log.info("Mapillary reachable: %d images near the Casbah", len(mapillary_images(3.06, 36.784)))

# %% [markdown]
# ## 4. The area of interest
#
# Drawn over OSM and Sentinel-2, then **frozen** (ADR-0002). Validation fails the phase
# if it is multi-part, the wrong size, or not tiled by the district strata.

# %%
from alger3d.aoi import aoi_area_km2, load_districts, validate_aoi

aoi_stats = validate_aoi(cfg)
log.info(
    "AOI %.2f km², districts differ by %.3f%%",
    aoi_stats["area_km2"],
    100 * aoi_stats["district_symdiff_share"],
)

districts = load_districts(cfg)
for _, row in districts.iterrows():
    registry.put(
        cfg, f"p0.districts.{row['district']}.area_km2", round(row.geometry.area / 1e6, 3), PHASE
    )

registry.put(cfg, "p0.aoi.area_km2", round(aoi_area_km2(cfg), 3), PHASE, "frozen in ADR-0002")

# %% [markdown]
# ## 5. Gate G0 — do the key height sources cover this area?
#
# If either returns nothing, the source is dropped **now**, with an ADR, rather than
# discovered missing in P5.

# %%
from alger3d.aoi import bbox_wgs84

region = ee.Geometry.Rectangle(list(bbox_wgs84(cfg)), proj=cfg.geo_crs, geodesic=False)
mosaic = (
    ee.ImageCollection(cfg.get("sources.google_25d.collection"))
    .filterBounds(region)
    .filter(ee.Filter.calendarRange(2023, 2023, "year"))
    .mosaic()
)
n_pixels = (
    mosaic.select("building_height")
    .reduceRegion(reducer=ee.Reducer.count(), geometry=region, scale=10, maxPixels=1e9)
    .getInfo()
)

pixel_count = int(next(iter(n_pixels.values()), 0) or 0)
g0_google = pixel_count > 0
registry.put(cfg, "p0.gate_g0.google_25d_pixels", pixel_count, PHASE)
log.info("Gate G0 — Google 2.5D returns data: %s", g0_google)

# %% [markdown]
# ## 6. QA

# %%
from alger3d.qa import QAReport, assert_range

qa = QAReport(PHASE)
qa.check("AOI is a single polygon", lambda: assert_range([aoi_stats["n_parts"]], 1, 1, "n_parts"))
qa.check(
    "AOI area within plan",
    lambda: assert_range(
        [aoi_stats["area_km2"]],
        cfg.get("aoi.min_area_km2"),
        cfg.get("aoi.max_area_km2"),
        "area_km2",
    ),
)
qa.check(
    "districts tile the AOI",
    lambda: assert_range([aoi_stats["district_symdiff_share"]], 0, 0.01, "symdiff"),
)
qa.check("gate G0 passes", lambda: assert_range([float(g0_google)], 1, 1, "g0"))

print(qa.summary())
qa.raise_if_failed()
