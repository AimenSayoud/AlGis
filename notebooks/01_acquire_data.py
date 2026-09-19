# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P1 — Remote data acquisition
#
# Every input, downloaded in code, each with a manifest row carrying source, URL,
# version, licence, licence class and SHA-256. A raw file without a manifest row does
# not exist as far as the pipeline is concerned.
#
# Run deliberately — this is not part of `make all`. Tickets `G-001` to `G-006`.

# %% tags=["parameters"]
PHASE = "p1"
SKIP_EXISTING = True

# %%
import os
import subprocess

from alger3d import registry
from alger3d.aoi import bbox_wgs84
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.manifest import register, verify

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
WEST, SOUTH, EAST, NORTH = bbox_wgs84(cfg)
log.info("buffered AOI bbox: %.4f %.4f %.4f %.4f", WEST, SOUTH, EAST, NORTH)

# %% [markdown]
# ## Overture footprints — the primary layer
#
# Overture's GERS id becomes `bid` everywhere downstream.

# %%
out = cfg.path("raw", "overture", "buildings.parquet")
if not (SKIP_EXISTING and out.exists()):
    subprocess.run(
        [
            "overturemaps",
            "download",
            f"--bbox={WEST},{SOUTH},{EAST},{NORTH}",
            "-f",
            "geoparquet",
            "--type=building",
            "-o",
            str(out),
        ],
        check=True,
    )
register(
    cfg,
    out,
    "Overture Maps buildings",
    "overturemaps CLI",
    "ODbL",
    "open",
    version="<release id — read from the CLI output>",
)

# %% [markdown]
# ## Google Open Buildings 2.5D — 2016, 2019, 2023
#
# Downloaded synchronously and tiled, so the notebook needs no attendance. The native
# raster is ~0.5 m with an effective resolution near 4 m; 1 m keeps the edges usable
# while staying inside the download limits. Three years serve both the height ensemble
# and the P8 change layer.

# %%
import ee
import geemap

ee.Initialize(project=os.environ["GEE_PROJECT"])
g25 = cfg.get("sources.google_25d")
region = ee.Geometry.Rectangle([WEST, SOUTH, EAST, NORTH], proj=cfg.geo_crs, geodesic=False)
collection = ee.ImageCollection(g25["collection"]).filterBounds(region)

for year in g25["years"]:
    out = cfg.path("raw", "google_25d", f"ob25d_{year}_1m.tif")
    if SKIP_EXISTING and out.exists():
        log.info("%s already downloaded", out.name)
    else:
        image = (
            collection.filter(ee.Filter.calendarRange(year, year, "year"))
            .mosaic()
            .select(["building_presence", "building_height", "building_fractional_count"])
            .toFloat()
        )
        geemap.download_ee_image(
            image,
            filename=str(out),
            region=region,
            crs=cfg.work_crs,
            scale=g25["download_scale_m"],
        )
    register(
        cfg,
        out,
        "Google Open Buildings 2.5D Temporal v1",
        g25["collection"],
        g25["licence"],
        g25["licence_class"],
        version=str(year),
        notes=f"{g25['download_scale_m']} m resample; native ~0.5 m, effective ~4 m",
    )

# %% [markdown]
# ## Terrain — GLO-30 (DSM, open) and FABDEM (DTM, non-commercial)
#
# FABDEM is CC-BY-NC-SA-4.0. Its licence class is what drives the `_open` / `_research`
# split for everything derived from it, and `alger3d.export` enforces that split.

# %%
glo = cfg.get("sources.glo30")
out = cfg.path("raw", "glo30", f"{glo['tile']}.tif")
if not (SKIP_EXISTING and out.exists()):
    subprocess.run(
        [
            "aws",
            "s3",
            "cp",
            "--no-sign-request",
            f"{glo['s3']}/{glo['tile']}/{glo['tile']}.tif",
            str(out),
        ],
        check=True,
    )
register(
    cfg,
    out,
    "Copernicus DEM GLO-30",
    f"{glo['s3']}/{glo['tile']}",
    glo["licence"],
    glo["licence_class"],
    notes="DSM, EGM2008",
)

# %% [markdown]
# FABDEM is downloaded from data.bris as a regional zip; extract only the tile for this
# area. Record the licence text alongside it.

# %%
fab = cfg.get("sources.fabdem")
out = cfg.path("raw", "fabdem", fab["tile"])
assert out.exists(), (
    f"Download N30E000-N40E010_FABDEM_V1-0.zip from data.bris and extract {fab['tile']} "
    f"to {out.parent}. Automated retrieval is not offered because the licence must be "
    "accepted interactively."
)
register(
    cfg,
    out,
    "FABDEM v1-0",
    "https://data.bris.ac.uk/data/dataset/FABDEM",
    fab["licence"],
    fab["licence_class"],
    notes="DTM, EGM2008. NON-COMMERCIAL — research variant only",
)

# %% [markdown]
# ## OSM buildings, levels and streets

# %%
import json

import requests

query = f"""
[out:json][timeout:180];
(
  way["building"]({SOUTH},{WEST},{NORTH},{EAST});
  relation["building"]({SOUTH},{WEST},{NORTH},{EAST});
  way["highway"]({SOUTH},{WEST},{NORTH},{EAST});
);
out geom;
"""
out = cfg.path("raw", "osm", "overpass_buildings_streets.json")
if not (SKIP_EXISTING and out.exists()):
    headers = {"User-Agent": "Alger3D-Research-Project/0.1.0 (aimen.sayoud.polska@gmail.com)"}
    endpoints = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    ]
    response = None
    for endpoint in endpoints:
        try:
            r = requests.post(endpoint, data={"data": query}, headers=headers, timeout=180)
            if r.status_code == 200:
                response = r
                break
        except Exception as e:
            log.warning("Overpass endpoint %s failed: %s", endpoint, e)
    if response is None:
        raise RuntimeError("All Overpass endpoints timed out or failed")
    response.raise_for_status()
    out.write_text(json.dumps(response.json()), encoding="utf-8")
register(
    cfg,
    out,
    "OpenStreetMap via Overpass",
    "https://overpass-api.de/api/interpreter",
    "ODbL",
    "open",
)

elements = json.loads(out.read_text())["elements"]
n_buildings = sum(1 for e in elements if "building" in e.get("tags", {}))
n_levels = sum(1 for e in elements if "building:levels" in e.get("tags", {}))
registry.put(cfg, "p1.osm.n_buildings", n_buildings, PHASE)
registry.put(
    cfg,
    "p1.osm.n_with_levels",
    n_levels,
    PHASE,
    "OSM levels are a weak but independent height source",
)

# %% [markdown]
# ## Sentinel-2 summer composite
#
# Cloud-masked median at 10 m, for roof tinting in P8 and visual QA.

# %%
import odc.stac
import pystac_client

s2 = cfg.get("sources.s2")
catalog = pystac_client.Client.open(s2["stac"])
items = list(
    catalog.search(
        collections=[s2["collection"]],
        bbox=[WEST, SOUTH, EAST, NORTH],
        datetime=s2["datetime"],
        query={"eo:cloud_cover": {"lt": s2["max_cloud"]}},
    ).items()
)
log.info("%d Sentinel-2 items", len(items))

cube = odc.stac.load(
    items,
    bands=["red", "green", "blue", "scl"],
    bbox=[WEST, SOUTH, EAST, NORTH],
    crs=cfg.work_crs,
    resolution=10,
    chunks={},
)
# SCL classes 4 (vegetation), 5 (bare), 6 (water) and 7 (unclassified) are usable land.
clear = cube.where(cube.scl.isin([4, 5, 6, 7]))
composite = clear[["red", "green", "blue"]].median("time").compute()

from alger3d.raster import write_cog

out = cfg.path("raw", "sentinel2", "s2_summer_median.tif")
write_cog(composite.to_array("band"), out)
register(
    cfg,
    out,
    "Sentinel-2 L2A",
    s2["stac"],
    s2["licence"],
    s2["licence_class"],
    notes=f"median of {len(items)} items: {[i.id for i in items][:5]}",
)

# %% [markdown]
# ## ICESat-2 ATL03 and ATL08
#
# Expect only a few tracks crossing a 2 km² area. That sparseness is why ICESat-2
# validates the other references rather than replacing them.

# %%
import earthaccess

from alger3d.icesat2 import download_granules, search_granules

earthaccess.login(strategy="environment")
granules = search_granules(cfg)
paths = download_granules(cfg, granules)
for path in paths:
    register(
        cfg,
        path,
        "ICESat-2 (NASA/NSIDC)",
        "earthaccess",
        cfg.get("sources.icesat2.licence"),
        cfg.get("sources.icesat2.licence_class"),
        notes="ellipsoidal heights — convert with ell_to_egm08 before any comparison",
    )
registry.put(cfg, "p1.icesat2.n_granules", len(paths), PHASE)

# %% [markdown]
# ## QA — every raw file accounted for

# %%
from alger3d.qa import QAReport, assert_range

status = verify(cfg, strict=False)
log.info(
    "manifest: %d ok, %d missing, %d changed",
    len(status["ok"]),
    len(status["missing"]),
    len(status["changed"]),
)

qa = QAReport(PHASE)
qa.check("no missing raw files", lambda: assert_range([len(status["missing"])], 0, 0, "missing"))
qa.check("no modified raw files", lambda: assert_range([len(status["changed"])], 0, 0, "changed"))
qa.check("ICESat-2 granules found", lambda: assert_range([len(paths)], 1, 1e6, "granules"))

print(qa.summary())
qa.raise_if_failed()
