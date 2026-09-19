# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P6a — Building the reference from online imagery
#
# The remote-only principle rules out visiting Algiers, so the ground truth is built by
# counting storeys in photographs other people have published (ADR-0003).
#
# Two things this notebook refuses to do, both of which would be easier:
#
# - **Store images.** Only identifiers, URLs, capture metadata and licences are kept.
# - **Fill gaps.** A building with no usable imagery stays NaN with a stated reason.
#   Copying a storey count from a near-identical neighbour would turn the reference into
#   a model of itself.
#
# Coverage follows drivable and walkable routes — precisely what Casbah alleys are not.
# That bias is measured here and reported with every accuracy figure. It is risk R6, the
# one most likely to weaken the headline result.
#
# Tickets `R-001`, `R-002`. Gate **G6**.

# %% tags=["parameters"]
PHASE = "p6a"
VARIANT = "research"

# %%
import geopandas as gpd
import pandas as pd

from alger3d import registry
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.streetlevel import coverage_bias, hits_to_frame, query_all, review_sheet

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
V = cfg["validation"]

buildings = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))

# %% [markdown]
# ## Stratified draw
#
# Quotas per district, fixed seed, small footprints excluded. The seed makes the draw
# reproducible; the stratification keeps the Casbah — the stratum the research question
# is about — from being under-sampled by chance.

# %%
eligible = buildings[~buildings["flag_small"]]
drawn = pd.concat(
    [
        eligible[eligible[cfg.get("aoi.district_column")] == district].sample(
            n=min(quota, int((eligible[cfg.get("aoi.district_column")] == district).sum())),
            random_state=cfg.seed,
        )
        for district, quota in V["strata"].items()
    ]
)
log.info(
    "drew %d buildings: %s",
    len(drawn),
    drawn[cfg.get("aoi.district_column")].value_counts().to_dict(),
)

# %% [markdown]
# ## Query every platform
#
# One platform being unreachable must not abort a 120-building sweep, so failures are
# skipped. Per-platform hit counts are recorded, which is how a silently failing
# platform becomes visible rather than looking like genuine absence of imagery.

# %%
import concurrent.futures

centroids = drawn.to_crs(cfg.geo_crs).geometry.centroid
candidates = []


def _query_building(args):
    bid, pt_x, pt_y = args
    hits = query_all(
        pt_x,
        pt_y,
        radius_m=cfg.get("sources.streetlevel.search_radius_m"),
        platforms=tuple(cfg.get("sources.streetlevel.platforms")),
        limit=cfg.get("sources.streetlevel.max_images_per_building"),
    )
    return bid, hits


tasks = [(row["bid"], pt.x, pt.y) for (_, row), pt in zip(drawn.iterrows(), centroids)]
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
    for bid, hits in executor.map(_query_building, tasks):
        if hits:
            candidates.append(hits_to_frame(hits, bid))
        log.info("%s: %d candidate images", bid, len(hits))

candidates = pd.concat(candidates, ignore_index=True) if candidates else pd.DataFrame()
candidates.to_parquet(cfg.path("raw", "reference", "reference_candidates.parquet"))

by_platform = candidates["platform"].value_counts().to_dict() if len(candidates) else {}
for platform, count in by_platform.items():
    registry.put(cfg, f"p6a.candidates.{platform}", int(count), PHASE)

# %% [markdown]
# ## The review sheet
#
# Plain HTML with links, sorted by camera bearing so the reviewer sees the façade-facing
# images first. Nothing is downloaded or cached — each link opens the platform's own
# page with its licence attached.

# %%
sheet = review_sheet(
    candidates,
    cfg.path("outputs", "tables", "p6a_review_sheet.html"),
    title=f"P6a storey review — {drawn['bid'].nunique()} buildings",
)
log.info("review sheet: %s", sheet)

# %% [markdown]
# ---
#
# ## → Human step
#
# This is the **only** point in the pipeline that waits for a person, and it waits for a
# judgement rather than a button press.
#
# Open the review sheet and fill `data/00_raw/reference/reference_sample.csv` with:
#
# | Column | Meaning |
# |---|---|
# | `bid` | Building identifier |
# | `storeys` | Storeys counted above ground; blank if not determinable |
# | `tall_ground_floor` | Commercial ground floor, visibly taller |
# | `parapet` | Roof parapet or plant room visible |
# | `h_ref` | `alger3d.streetlevel.reference_height(...)` — same conversion as `h_osm` |
# | `h_ref_unc` | 1σ, in metres |
# | `evidence_ids` | Image identifiers used, semicolon-separated |
# | `confidence` | `A` clear · `B` partial · `C` doubtful |
# | `reason_unassessed` | Why, when `h_ref` is blank |
#
# Google Earth may be opened to sanity-check a doubtful case. It is **never** recorded
# as evidence (ADR-0003).
#
# ---

# %% [markdown]
# ## After the review: gate G6 and the coverage bias

# %%
reference_path = cfg.path("raw", "reference", "reference_sample.csv")
if not reference_path.exists():
    log.warning("reference_sample.csv not written yet — stop here, review, then re-run from below")
else:
    reference = pd.read_csv(reference_path).merge(
        buildings[
            [
                "bid",
                cfg.get("aoi.district_column"),
                "area_m2",
                "slope_deg",
                "shared_wall_ratio",
                "w_gap",
            ]
        ],
        on="bid",
        how="left",
    )
    n_assessed = int(reference["h_ref"].notna().sum())
    passed_g6 = n_assessed >= V["min_assessed"]
    log.info(
        "G6: %d buildings assessed (need %d) — %s",
        n_assessed,
        V["min_assessed"],
        "pass" if passed_g6 else "FAIL",
    )

    registry.put(cfg, "p6a.all.n_assessed", n_assessed, PHASE, "gate G6")
    registry.put(cfg, "gates.g6.passed", bool(passed_g6), PHASE)
    for district, group in reference.groupby(cfg.get("aoi.district_column")):
        registry.put(cfg, f"p6a.{district}.n_assessed", int(group["h_ref"].notna().sum()), PHASE)

    # %% [markdown]
    # The honest accounting for R6: how does the assessed sample differ from the part of
    # the draw that had no usable imagery? Any significant difference qualifies every
    # accuracy figure derived from it.

    # %%
    bias = coverage_bias(reference, by=cfg.get("aoi.district_column"))
    print(bias.round(3).to_string(index=False))
    registry.put_table(
        cfg,
        bias,
        [cfg.get("aoi.district_column"), "predictor"],
        ["n_assessed", "n_missing", "median_assessed", "median_missing", "p_value"],
        prefix="p6a.bias",
        phase=PHASE,
        ndigits=3,
    )

    reference.to_csv(cfg.path("outputs", "tables", "reference_with_context.csv"), index=False)
