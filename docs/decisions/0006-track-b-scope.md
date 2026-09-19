# ADR-0006: Track B claims deformation velocities only, never building heights

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P9
- **Deciders:** Aymen

## Context

Persistent-scatterer InSAR can, in principle, estimate the elevation of each scatterer
alongside its velocity, which invites using it as a height source. In dense urban fabric
at C-band, the dominant scattering mechanism is the **double bounce** at the wall-ground
corner. The apparent scatterer therefore sits near the base of the façade, not on the
roof. In the Casbah, where façades line alleys 1.5-3 m wide, this is the rule rather than
the exception.

A PS "height" in this setting measures where the radar energy comes from. Publishing it
as a building height would be wrong in a way that is hard for a reader to catch.

## Decision

Track B estimates and reports **deformation only**: `v_los_asc`, `v_los_desc`, and their
decomposition into `v_up` and `v_east` in mm/yr, linked to buildings and slope units.

Scatterer elevations are analysed as an **exploratory scatterer-position study** — where,
relative to `z_base` and `z_roof`, the coherent points sit — and are framed that way in
every output. No PS-derived height enters the ensemble, the CityJSON model or any
accuracy metric.

North-south motion is not estimated. Both Sentinel-1 geometries fly close to
north-south, so the north component of the line-of-sight vector is small and the system
is near-degenerate. The decomposition assumes `v_north = 0`; real northward motion leaks
into the estimates, and that leakage is stated rather than implied.

## Consequences

- RQ3 asks what deformation the transect shows, not what heights InSAR can recover.
- Layover and shadow masks from the geometry files are applied before anything is
  reported. Ascending looks approximately east, descending approximately west, so the two
  geometries fail on opposite slopes; a building needs valid points in **both** to be
  decomposed. Gate G5 measures how often that happens.
- The sign convention is derived from flight heading and look side, not inherited from a
  processor's angle definition, and is locked by tests asserting the physical facts: an
  ascending pass has negative east sensitivity, a descending one positive.
- The scatterer-position analysis remains scientifically interesting — it is evidence
  about urban scattering in a medina — without being a height claim.

## Alternatives considered

| Option | Why not |
|---|---|
| Use PS heights as a fifth ensemble source | Measures the wall-ground corner, not the roof; would bias the ensemble low and no reference could separate that from genuine error |
| Drop the scatterer-height analysis entirely | It is a real observation about C-band scattering in dense fabric; framing fixes it, deletion wastes it |
| Solve for `v_north` as well | The system is near-degenerate; the estimate would be noise presented as a measurement |

## Verification

`pytest tests/test_insar.py` — especially `test_ascending_looks_west_so_east_motion_moves_away`,
`test_descending_looks_east_so_east_motion_approaches`,
`test_north_motion_leaks_into_the_estimate_as_documented` and
`test_two_similar_geometries_give_nan_not_amplified_noise`.
