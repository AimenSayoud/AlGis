# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
