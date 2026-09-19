# ADR-0001: Working CRS is EPSG:32631 and the internal vertical datum is EGM2008

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P0
- **Deciders:** Aymen

## Context

The project mixes data in at least four vertical references: Copernicus GLO-30 and FABDEM
are EGM2008 orthometric; ICESat-2 photon heights are WGS84 ellipsoidal; CesiumJS expects
ellipsoidal Z; MapLibre terrain tiles encode whatever DEM they were built from.

Over Algiers the EGM2008 geoid sits roughly 40 m above the WGS84 ellipsoid. Confusing the
two does not produce a subtly wrong building — it produces a 15 m house modelled as 55 m,
with nothing in the pipeline complaining. This is risk R1 and it is the single most
likely way for the project to publish a wrong number.

## Decision

All metric computation happens in **EPSG:32631** (UTM 31N). All absolute elevations are
**EGM2008 orthometric**. Storage and interchange use EPSG:4326; web tiles use EPSG:3857.

Naming carries the datum, and the code enforces it:

- `z_*` is an absolute elevation in EGM2008.
- `h_*` is a height above local ground.
- `*_ell` is an ellipsoidal elevation and must be converted before it meets anything else.

`alger3d.crs.ell_to_egm08` **raises** `GeoidGridMissingError` when PROJ has no EGM2008
grid. It does not fall back, warn, or return the input. A missing grid stops the run.

## Consequences

- The PROJ EGM2008 grid becomes a hard dependency (`proj-data` in `environment.yml`).
  Environments without it cannot run any ICESat-2 or Cesium work, and say so loudly.
- Two datum tests skip rather than pass when the grid is absent. A skip is a visible
  statement that the check did not happen; a pass would be a lie.
- Cesium export needs an explicit `egm08_to_ell` round trip and carries `_ell` columns.
- Every layer's datum is recorded in `docs/data_dictionary.md` at harmonisation time.

## Alternatives considered

| Option | Why not |
|---|---|
| Work in ellipsoidal heights throughout | Every published height would need a conversion the reader cannot verify; DEM products are distributed as orthometric |
| Convert lazily, at export only | Mixed-datum arithmetic would happen in between and be invisible |
| Warn instead of raising on a missing grid | Warnings are not read in a notebook; a wrong number that runs is worse than a crash |

## Verification

`pytest tests/test_crs.py` — in particular
`test_conversion_raises_rather_than_returning_the_input_unchanged` and
`test_geoid_separation_over_algiers_is_about_forty_metres`.
