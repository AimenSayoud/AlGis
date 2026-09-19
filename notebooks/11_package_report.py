# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P11 — Packaging, report and release
#
# Reproduce the whole pipeline on a clean clone, render the report from the metrics
# registry, and verify that no number in it was typed by hand.
#
# Ticket `P-001`.

# %% tags=["parameters"]
PHASE = "p11"

# %%
import subprocess

from alger3d import registry
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.manifest import verify

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)

# %% [markdown]
# ## Raw data still matches the manifest
#
# `data/00_raw/` is immutable. If a checksum has changed, something edited raw data and
# every downstream number is suspect.

# %%
status = verify(cfg, strict=True)
log.info("manifest verified: %d files intact", len(status["ok"]))

# %% [markdown]
# ## Both licence variants
#
# `_open` carries no FABDEM- or VHR-derived column; `_research` may carry everything and
# is CC-BY-NC-SA. The check refuses rather than trusting the operator (risk R4).

# %%
import geopandas as gpd

from alger3d.export import ExportError, check_variant, to_cityjson, web_attributes

buildings = gpd.read_parquet(cfg.path("processed", "buildings_heights_research.parquet"))

OPEN_ONLY_DROP = ["h_glo_nd", "h_vhr", "z_base", "z_roof"]
for variant, frame in (
    ("research", buildings),
    ("open", buildings.drop(columns=[c for c in OPEN_ONLY_DROP if c in buildings.columns])),
):
    try:
        check_variant(frame, cfg, variant)
    except ExportError as exc:
        log.error("%s variant blocked: %s", variant, exc)
        raise
    if variant == "research":
        to_cityjson(
            frame[frame["h_ens"].notna()],
            cfg.path("outputs", "model", f"alger3d_lod1_{variant}.city.json"),
            cfg,
        )
    web_attributes(frame).to_file(
        cfg.path("outputs", "web", f"buildings_{variant}.geojson"), driver="GeoJSON"
    )
    log.info("%s variant exported", variant)

# %% [markdown]
# ## Render the report from the registry
#
# Every number in the report comes from `metrics_registry.json`. The check fails if the
# template contains a bare decimal, or if the committed report has drifted from what the
# registry now says.

# %%
subprocess.run(
    ["python3", str(cfg.root / "scripts" / "check_registry_sync.py"), "--write"],
    check=True,
    cwd=cfg.root,
)
subprocess.run(
    ["python3", str(cfg.root / "scripts" / "check_registry_sync.py")], check=True, cwd=cfg.root
)

keys = registry.keys(cfg)
log.info(
    "registry holds %d keys across phases %s", len(keys), sorted({k.split(".")[0] for k in keys})
)

# %% [markdown]
# ## Full gate check

# %%
subprocess.run(["make", "check"], check=True, cwd=cfg.root)

# %% [markdown]
# ## Release checklist
#
# - [ ] `make all` reproduces the registry from raw data on a clean clone
# - [ ] `reports/final_report.md` rendered and committed
# - [ ] README, `docs/data_dictionary.md` and `docs/ATTRIBUTION.md` current
# - [ ] CHANGELOG updated; every ADR either accepted or superseded
# - [ ] `_open` and `_research` bundles built, attributions verified
# - [ ] Tag `v1.0`; archive to Zenodo for a DOI
# - [ ] Viewer deployed and linked from the README

# %%
print(registry.to_frame(cfg).to_string(index=False))
