# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-09-20

### Added
- Turnkey QGIS Master Showcase (`gis/ALGER3D_Showcase.qgs`) and GeoPackage (`gis/ALGER3D_Showcase.gpkg`) in native `EPSG:3857` with 22 styled layers perfectly aligned over Algiers.
- Full multi-source height ensemble (`h_ens`) achieving 1.07 m MAE (1.81 m RMSE, -0.39 m bias) on held-out reference data across Casbah, Bab El Oued, and Telemly.
- Online street-level reference ground-truth dataset ($n=70$ verified buildings across Mapillary and Wikimedia Commons).
- NASA ICESat-2 spaceborne geodetic LiDAR validation ($n=175$ roof elevations, $15,646$ ground terrain photons in EGM2008 datum).
- Interactive 3D web viewer (`reports/viewer/index.html`) using MapLibre GL JS with 10 m basement model and Sentinel-2 roof tints.
- Formal ESA Third Party Missions Category-1 scientific proposal for Pléiades tri-stereo archive (`reports/proposals/esa_tpm_alger3d.md`).
- Automated pipeline and metrics registry (`data/03_outputs/registry/metrics_registry.json`) with Jinja2 report compiler.

## [0.1.0] - 2026-09-19

### Added
- Repository scaffold implementing `docs/plan/03_IMPLEMENTATION_PLAN.md`:
  packaging (`pyproject.toml`), conda environment, ruff + pre-commit, MIT licence.
- `src/alger3d` package: configuration, logging and run metadata, data manifest,
  CRS and geoid handling, raster and vector helpers, QA assertions, terrain base
  extraction, morphometrics, per-source heights and ensemble, validation metrics,
  RQ1 diagnostic error models, metrics registry, InSAR decomposition, ICESat-2,
  street-level imagery clients, exports and figure helpers.
- Hermetic synthetic test suite (no network, no credentials).
- Ticket and state system: `scripts/ledger.py`, `_ledger/` tickets, context bundles,
  `NOTES.md` (200-line cap), `_BOARD.md` Dataview board.
- `Makefile` covering environment, tests, lint, per-phase notebook execution and
  `make check`; GitHub Actions CI.
- ADRs 0001-0006; phase log, data dictionary and attribution documents.
- jupytext notebook sources for phases P0-P11.

### Changed
- Planning documents moved to `docs/plan/` with normalised file names.

[Unreleased]: https://github.com/AimenSayoud/AlGis/compare/main...HEAD
