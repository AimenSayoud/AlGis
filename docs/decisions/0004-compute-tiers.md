# ADR-0004: Three compute tiers, with cloud jobs polled in code

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P0
- **Deciders:** Aymen

## Context

The workload splits into three very different shapes. Vector work, zonal statistics,
validation and the viewer run comfortably on a laptop. InSAR time-series processing and
VHR stereo photogrammetry need Linux-only builds and well over 16 GB of RAM. Raster
extraction from Earth Engine happens on Google's infrastructure regardless.

Mixing them in one environment produces a conda solve that either fails or takes an hour,
and MintPy's dependencies conflict with the analysis stack outright.

## Decision

Three declared tiers:

- **T1 — local.** Conda environment `alger3d`. Phases P0-P8: vectors, terrain, heights,
  validation, diagnostics, exports, viewer, tests.
- **T2 — cloud.** Earth Engine, CDSE (openEO / Sentinel Hub), ASF HyP3, and a Linux
  worker or Docker image for CARS, Bulldozer and MintPy. Phases P1 extraction, P9, P10.
- **T3 — storage.** Local disk plus cloud storage; Zenodo for the release.

**Rule:** anything needing Linux-only builds or more than 16 GB of RAM runs in T2 via a
script with a logged configuration. The notebook submits, **polls**, downloads and
analyses — it never waits for a human to check a job and click download.

MintPy gets its own environment (`conda create -n mintpy -c conda-forge mintpy`); CARS
and Bulldozer run from Docker images.

## Consequences

- Every notebook runs top to bottom unattended. The only human step in the entire
  pipeline is the P6a storey review, which is a judgement, not a wait.
- Earth Engine exports are synchronous and tiled (`geemap.download_ee_image`) rather than
  routed through Drive, so P1 needs no manual retrieval step.
- HyP3 jobs are submitted with `hyp3.watch(jobs)`, which blocks and polls.
- Three environments must be kept in step. Each pins its own lock file, and
  `write_run_metadata` records the versions actually used in every run.
- Cloud processing quotas (HyP3 credits, Earth Engine export limits) become real
  constraints and appear in the risk register as R7 and R8.

## Alternatives considered

| Option | Why not |
|---|---|
| One environment for everything | MintPy and the analysis stack do not co-solve |
| All processing local | CARS and MintPy exceed the available memory |
| Manual download of cloud results | Breaks `make all` reproducibility and invites undocumented steps |

## Verification

`make p0` checks every service login; `reports/runs/*.json` records the environment of
each run. A notebook that waits for a human fails the phase definition of done.
