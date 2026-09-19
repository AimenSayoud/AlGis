# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P9b — MintPy time series and the up/east decomposition
#
# Track B claims **deformation velocities only**. C-band scattering in dense fabric is
# dominated by the double bounce at the wall–ground corner, so a persistent scatterer
# sits near the base of a façade, not on a roof. Scatterer elevation is reported as a
# scatterer-position analysis and never as a building height (ADR-0006).
#
# Tickets `I-002`, `I-003`. Gate **G5**.

# %% tags=["parameters"]
PHASE = "p9b"
VARIANT = "research"

# %%
import geopandas as gpd
import numpy as np

from alger3d import registry
from alger3d.config import load_config
from alger3d.insar import (
    ASCENDING_HEADING_DEG,
    DESCENDING_HEADING_DEG,
    decompose_up_east,
    decompose_up_east_sigma,
    los_unit_vector,
    mintpy_azimuth_to_heading,
    significance_flag,
)
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import open_raster, resample_match, write_cog

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
INSAR = cfg["insar"]

# %% [markdown]
# ## MintPy SBAS, one run per geometry
#
# Reference point on stable ground, chosen by coherence and away from slopes. A
# reference sitting on a moving slope makes every other pixel move the opposite way.

# %%
import subprocess

for geometry in ("asc", "desc"):
    config_path = cfg.root / "config" / "mintpy" / f"alger3d_{geometry}.cfg"
    assert config_path.exists(), (
        f"write {config_path.relative_to(cfg.root)} with mintpy.load.processor = hyp3 "
        "before running this phase"
    )
    subprocess.run(["smallbaselineApp.py", str(config_path)], check=True)

# %% [markdown]
# ## Load velocities and geometry
#
# The heading is derived from MintPy's `azimuthAngle` and then **checked against the
# nominal Sentinel-1 headings**. A heading far from 347° or 193° means the convention
# has changed and the decomposition would silently flip the east component.

# %%
import h5py

velocities, geometries, sigmas = {}, {}, {}
for geometry, nominal in (("asc", ASCENDING_HEADING_DEG), ("desc", DESCENDING_HEADING_DEG)):
    base = cfg.path("raw", "sentinel1", "hyp3", geometry, "mintpy")
    with h5py.File(base / "velocity.h5", "r") as f:
        velocities[geometry] = np.asarray(f["velocity"]) * 1000.0  # m/yr → mm/yr
        sigmas[geometry] = np.asarray(f["velocityStd"]) * 1000.0
    with h5py.File(base / "geometryGeo.h5", "r") as f:
        incidence = np.asarray(f["incidenceAngle"])
        azimuth = np.asarray(f["azimuthAngle"])

    heading = mintpy_azimuth_to_heading(azimuth)
    median_heading = float(np.nanmedian(heading))
    assert abs(((median_heading - nominal + 180) % 360) - 180) < 15, (
        f"{geometry} median heading {median_heading:.1f}° is far from the nominal "
        f"{nominal}°; check MintPy's azimuth convention before trusting the decomposition"
    )
    geometries[geometry] = los_unit_vector(incidence, heading)
    log.info(
        "%s: median incidence %.1f°, heading %.1f°",
        geometry,
        float(np.nanmedian(incidence)),
        median_heading,
    )

log.info(
    "east sensitivity — ascending %.3f, descending %.3f (signs must differ)",
    float(np.nanmedian(geometries["asc"].east)),
    float(np.nanmedian(geometries["desc"].east)),
)

# %% [markdown]
# ## Decompose
#
# Assumes `v_north = 0`: both geometries fly close to north–south, so the system is
# near-degenerate in that direction. Real northward motion leaks into these estimates,
# and where the two geometries are too similar the result is NaN rather than amplified
# noise.

# %%
v_up, v_east = decompose_up_east(
    velocities["asc"],
    velocities["desc"],
    geometries["asc"],
    geometries["desc"],
)
sigma_up, sigma_east = decompose_up_east_sigma(
    sigmas["asc"],
    sigmas["desc"],
    geometries["asc"],
    geometries["desc"],
)

# %% [markdown]
# ## Link to buildings

# %%
buildings = gpd.read_parquet(cfg.path("processed", f"buildings_enriched_{VARIANT}.parquet"))
buffered = buildings.copy()
buffered["geometry"] = buildings.geometry.buffer(INSAR["building_buffer_m"])

from alger3d.heights import zonal

for name, field in (("v_up", v_up), ("v_east", v_east)):
    raster = open_raster(cfg.path("interim", "v_reference_grid.tif")).copy(data=field)
    write_cog(raster, cfg.path("outputs", "model", f"{name}.tif"))
    stats = zonal(raster, buffered, ["median", "count"], id_col="bid").set_index("bid")
    buildings[name] = stats.iloc[:, 0].reindex(buildings["bid"]).to_numpy()
    if name == "v_up":
        buildings["n_insar_pts"] = stats.iloc[:, 1].reindex(buildings["bid"]).to_numpy()

# %% [markdown]
# ## Gate G5 — is there enough coverage in *both* geometries?

# %%
coverage = float((buildings["n_insar_pts"] >= INSAR["min_points_per_building"]).mean())
passed_g5 = coverage >= INSAR["min_geometry_coverage"]
log.info(
    "G5: %.1f%% of buildings have points in both geometries (need %.0f%%) — %s",
    100 * coverage,
    100 * INSAR["min_geometry_coverage"],
    "building-level analysis" if passed_g5 else "area-level analysis only",
)

registry.put(cfg, "p9.all.geometry_coverage", round(coverage, 3), PHASE, "gate G5")
registry.put(cfg, "gates.g5.passed", bool(passed_g5), PHASE)

# %% [markdown]
# ## Significance
#
# Against the spread over stable ground, not the formal per-pixel uncertainty: that
# absorbs residual atmospheric and orbital error, which the formal estimate does not.

# %%
stable_sigma = float(np.nanstd(v_up[np.isfinite(v_up)]))
buildings["flag_moving"] = significance_flag(
    buildings["v_up"].to_numpy(), stable_sigma, INSAR["significance_sigma"]
)

summary = (
    buildings.groupby(cfg.get("aoi.district_column"))
    .agg(
        v_up_median=("v_up", "median"),
        v_east_median=("v_east", "median"),
        share_moving=("flag_moving", "mean"),
    )
    .round(3)
)
print(summary.to_string())

registry.put_table(
    cfg,
    summary.reset_index(),
    [cfg.get("aoi.district_column")],
    ["v_up_median", "v_east_median", "share_moving"],
    prefix="p9",
    phase=PHASE,
    ndigits=3,
)
registry.put(cfg, "p9.all.share_moving", round(float(buildings["flag_moving"].mean()), 3), PHASE)

# %% [markdown]
# ## Exploratory: where do the scatterers sit?
#
# Reported relative to `z_base` and `z_roof`. If the distribution clusters near the
# base — as double-bounce scattering predicts — that is a finding about C-band
# scattering in a medina, and confirms why no PS height enters the ensemble.

# %%
buildings.to_parquet(cfg.path("processed", f"buildings_deformation_{VARIANT}.parquet"))
log.info("Track B complete: velocities only, no height claim (ADR-0006)")
