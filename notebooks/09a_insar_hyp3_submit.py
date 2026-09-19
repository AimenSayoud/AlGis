# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P9a — Submit HyP3 burst interferograms
#
# Runs **once** per stack. Jobs are submitted and then polled in code, so the notebook
# runs unattended for the hours the cloud takes (ADR-0004).
#
# Ticket `I-001`.

# %% tags=["parameters"]
PHASE = "p9a"
GEOMETRIES = ("ASCENDING", "DESCENDING")

# %%
import itertools

import asf_search as asf
import hyp3_sdk as sdk

from alger3d import registry
from alger3d.aoi import load_aoi
from alger3d.config import load_config
from alger3d.logging_utils import get_logger, write_run_metadata

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
S1 = cfg["sentinel1"] if "sentinel1" in cfg else cfg.get("sources.sentinel1")
wkt = load_aoi(cfg, crs=cfg.geo_crs).geometry.iloc[0].wkt

# %% [markdown]
# ## Find bursts
#
# One burst per geometry covering the area of interest, from a single track and swath.
# Mixing tracks would mix incidence geometries within one stack.

# %%
stacks = {}
for direction in GEOMETRIES:
    results = asf.search(
        dataset=asf.DATASET.SLC_BURST,
        intersectsWith=wkt,
        flightDirection=direction,
        start=S1["start"],
        end=S1["end"],
    )
    by_burst = {}
    for scene in results:
        by_burst.setdefault(scene.properties["burst"]["fullBurstID"], []).append(scene)
    chosen = max(by_burst.items(), key=lambda kv: len(kv[1]))
    stacks[direction] = sorted(chosen[1], key=lambda s: s.properties["startTime"])
    log.info("%s: burst %s with %d acquisitions", direction, chosen[0], len(stacks[direction]))

# %% [markdown]
# Note the Sentinel-1B gap from December 2021 and include Sentinel-1C where available;
# a stack that silently thins out mid-series produces a velocity that is really a
# change in sampling.

# %%
import datetime as dt

for direction, scenes in stacks.items():
    years = sorted({s.properties["startTime"][:4] for s in scenes})
    log.info("%s coverage by year: %s", direction, years)


def small_baseline_pairs(scenes, max_days):
    """Pairs within the configured temporal baseline, ordered in time."""
    times = [
        dt.datetime.fromisoformat(s.properties["startTime"].replace("Z", "+00:00")) for s in scenes
    ]
    pairs = []
    for (i, a), (j, b) in itertools.combinations(enumerate(scenes), 2):
        if 0 < (times[j] - times[i]).days <= max_days:
            pairs.append((a, b))
    return pairs


# %% [markdown]
# ## Submit and poll

# %%
hyp3 = sdk.HyP3()
log.info("HyP3 credits remaining: %s", hyp3.check_credits())

jobs = sdk.Batch()
for direction, scenes in stacks.items():
    pairs = small_baseline_pairs(scenes, S1["max_temporal_baseline_days"])
    log.info("%s: %d pairs within %d days", direction, len(pairs), S1["max_temporal_baseline_days"])
    for reference, secondary in pairs:
        jobs += hyp3.submit_insar_isce_burst_job(
            reference.properties["sceneName"],
            secondary.properties["sceneName"],
            name=f"alger3d_{direction[:3].lower()}",
            looks=S1["looks"],
            apply_water_mask=True,
        )
    registry.put(cfg, f"p9.n_pairs.{direction[:3].lower()}", len(pairs), PHASE)

# %% [markdown]
# `watch` blocks and polls until every job finishes. This is what keeps the phase
# unattended rather than requiring someone to check a dashboard.

# %%
jobs = hyp3.watch(jobs)
target = cfg.path("raw", "sentinel1", "hyp3")
target.mkdir(parents=True, exist_ok=True)
paths = jobs.download_files(str(target))

from alger3d.manifest import register

for path in paths:
    register(
        cfg,
        path,
        "ASF HyP3 burst InSAR",
        "https://hyp3-api.asf.alaska.edu",
        cfg.get("sources.sentinel1.licence"),
        cfg.get("sources.sentinel1.licence_class"),
        version=",".join(sorted({job.job_id for job in jobs})[:3]),
        notes=f"looks {S1['looks']}, water mask applied",
    )
log.info("downloaded %d products", len(paths))
