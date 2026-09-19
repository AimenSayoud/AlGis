# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P10 — VHR stereo: the dense reference
#
# Runs only if gate **G4** passes, i.e. the ESA Third Party Missions proposal is granted
# (or a VHR collection over Algiers becomes available through Copernicus).
#
# This is what turns RQ1 from a set of univariate relationships on ~60 buildings into a
# properly fitted model on hundreds. The obligation that comes with it: raw imagery
# never leaves `data/00_raw/vhr/`, and every VHR-derived output is `_research` only.
#
# The reference must itself be validated before it is trusted as one — `h_vhr` is
# checked against the street-level sample and ICESat-2 first.
#
# Tickets `C-001`, `C-002`.

# %% tags=["parameters"]
PHASE = "p10"
VARIANT = "research"  # VHR-derived outputs are never open-licensed

# %%
import subprocess

import geopandas as gpd
import numpy as np

from alger3d import registry
from alger3d.config import load_config
from alger3d.heights import absolute_roof_raster, clip_height, robust_core, zonal
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.raster import open_raster

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE, extra={"variant": VARIANT})
H = cfg["heights"]

vhr_dir = cfg.path("raw", "vhr")
assert any(vhr_dir.glob("*")), (
    "No VHR imagery. This phase runs only after gate G4 (ticket C-001). "
    "Until then the diagnostics rest on the street-level and ICESat-2 references, "
    "with wider confidence intervals — which is the documented fallback."
)

# %% [markdown]
# ## CARS — stereo DSM
#
# Runs on a Linux worker in Docker (tier T2). The configuration is committed under
# `config/cars/` so the run is reproducible; the imagery is not, and must not be.

# %%
subprocess.run(["bash", str(cfg.root / "scripts" / "cars_run.sh")], check=True)
dsm = open_raster(cfg.path("interim", "vhr_dsm_0p5m.tif"))
log.info("CARS DSM: %s at %.2f m", dsm.shape, abs(dsm.rio.resolution()[0]))

# %% [markdown]
# ## Bulldozer — DTM from the DSM
#
# Tune the maximum object size so that large Casbah blocks are removed as objects while
# genuine terrain breaks are kept. Under-tuning leaves buildings in the terrain and
# every height above them collapses towards zero.

# %%
subprocess.run(["bash", str(cfg.root / "scripts" / "bulldozer_run.sh")], check=True)
vhr_dtm = open_raster(cfg.path("interim", "vhr_dtm_0p5m.tif"))

# %% [markdown]
# ## Co-registration
#
# Nuth & Kääb against GLO-30 on stable ground, then checked independently against
# ICESat-2 ground photons. A systematic vertical shift here would propagate into every
# height and look like a real bias.

# %%
import xdem

reference = xdem.DEM(str(cfg.path("interim", "dsm_glo30.tif")))
target = xdem.DEM(str(cfg.path("interim", "vhr_dsm_0p5m.tif")))
coreg = xdem.coreg.NuthKaab().fit(reference, target)
aligned = coreg.apply(target)

shift = float(np.hypot(*[coreg.meta.get(k, 0.0) for k in ("shift_x", "shift_y")]))
registry.put(cfg, "p10.coreg.shift_m", round(shift, 3), PHASE, "Nuth & Kääb against GLO-30")
log.info("co-registration shift: %.2f m", shift)

# %% [markdown]
# ## `h_vhr` — the same core-and-roof logic as every other source
#
# Using the identical extraction keeps the comparison fair: any bias in the method is
# shared, so a difference in the result is a difference in the data.

# %%
buildings = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))
cores = robust_core(buildings, registry.get(cfg, "p5.chosen.erode_m", 1.0), H["min_core_area_m2"])

ndsm = aligned - vhr_dtm
z_abs = absolute_roof_raster(ndsm, vhr_dtm)
stats = zonal(z_abs, cores, [f"quantile(q={H['quantile_roof']})"], id_col="bid").set_index("bid")
buildings["h_vhr"] = clip_height(
    stats.iloc[:, 0].reindex(buildings["bid"]).to_numpy() - buildings["z_base"].to_numpy(),
    H["min_height_m"],
    H["max_height_m"],
)
log.info("h_vhr available for %.1f%% of buildings", 100 * buildings["h_vhr"].notna().mean())

# %% [markdown]
# ## Is VHR actually a reliable reference?
#
# The question that decides whether the dense diagnostics mean anything. Validate
# `h_vhr` against the street-level sample and ICESat-2 **before** using it as truth.

# %%
import pandas as pd

from alger3d.validation import metrics_table

reference = pd.read_csv(cfg.path("raw", "reference", "reference_sample.csv"))
check = reference.merge(buildings[["bid", "h_vhr", cfg.get("aoi.district_column")]], on="bid")
table = metrics_table(
    check,
    ["h_vhr"],
    ref_col="h_ref",
    by=cfg.get("aoi.district_column"),
    n_boot=cfg.get("validation.n_bootstrap"),
    seed=cfg.seed,
)
print(table.round(2).to_string(index=False))

registry.put_table(
    cfg,
    table,
    [cfg.get("aoi.district_column"), "source"],
    ["n", "bias", "mae", "rmse", "mae_ci_lo", "mae_ci_hi"],
    prefix="p10.h_vhr_vs_ref",
    phase=PHASE,
    ndigits=2,
)

pooled_mae = table.query("source == 'h_vhr'")["mae"].iloc[-1]
log.info("VHR against the street-level reference: MAE %.2f m (target ≤ 1.5 m)", pooled_mae)

# %% [markdown]
# ## Re-run the diagnostics with a dense reference
#
# With n in the hundreds the full RQ1 model becomes defensible, and a cross-validated
# random forest with permutation importance can serve as a robustness check on the
# linear specification.

# %%
buildings.to_parquet(cfg.path("processed", f"buildings_vhr_{VARIANT}.parquet"))
log.info("now re-run 06b_validation_diagnostics with ref_col='h_vhr' (make p6)")

# %% [markdown]
# **Licence reminder.** Every output of this phase is `_research`. `alger3d.export`
# refuses to place an `h_vhr` column in an `_open` product, and raw imagery is never
# copied out of `data/00_raw/vhr/`.
