---
id: T-003
title: "Terrain resolution limits the medina, not the height product"
status: done
priority: high
progress: 100
assignee: "Aymen"
discipline: "terrain"
work_chain: "p4-terrain"
milestone: "M3"
dependencies: ["G-007", "T-001"]
blocks: ["R-004"]
completed: "2026-09-24"
sha: ""
pm-task: true
---

### Objective

RQ1 asks why global height products fail in a steep medina, and R-004 models that
failure against slope, canyon ratio, compactness and footprint size. The terrain
model is not among the predictors, yet heights are computed as `z_roof - z_base`,
so it is half of every measurement.

`scripts/analyse_terrain_resolution.py` measures what the 30 m FABDEM resolves
beneath each district. The statistic is **detrended local roughness**: fit a plane
to each building's 30 m neighbourhood and take the median absolute residual. A
smooth ramp gives 0 at any gradient; a staircase gives roughly half a riser.
`--calibrate` prints the same statistic for synthetic terraces of known height, so
the observed value can be read on a scale rather than asserted.

| district | gradient | buildings / 30 m pixel | roughness | p90 |
|---|---|---|---|---|
| Bab El Oued | 6.8 % | 1.3 | 0.323 m | 0.92 m |
| Telemly | 15.0 % | 1.8 | 0.363 m | 1.10 m |
| Casbah | 15.9 % | 3.8 | 0.400 m | 1.08 m |

Calibration, at the Casbah's gradient and building spacing:

| surface | roughness | p90 |
|---|---|---|
| smooth ramp | 0.000 m | 0.00 m |
| 1.0 m terraces | 0.305 m | 0.39 m |
| 2.0 m terraces | 0.286 m | 0.76 m |
| 3.0 m terraces | 0.714 m | 1.14 m |
| 4.0 m terraces | 0.952 m | 1.52 m |

So the ground is **not** locally planar — its roughness sits between the 2 m and
3 m terrace cases. The problem is elsewhere: that roughness is **the same in all
three districts**, 0.32 to 0.40 m, although their gradients differ by a factor of
two and their fabric could hardly be more different — reclaimed flat land at the
shore, a terraced medina, and modern blocks on a ridge. Local relief that does not
respond to terrain character is the signature of DEM noise and interpolation, not
of resolved form. The regional form is real (150 m of rise, correct gradients,
8.63 m RMS about the fitted plane in the Casbah); the building-scale form is not
demonstrably real anywhere.

Two corroborating measurements already in the registry:

* `p6.icesat2.ground.mae = 6.64 m`, rising to `9.42 m` on slopes above 15 degrees.
  Casbah buildings have a median `h_ens` of 11.5 m, so terrain error is comparable
  to the quantity being measured.
* `p2.glo30_minus_fabdem.built_median = 3.43 m`. FABDEM removed only 3.4 m beneath
  built areas where buildings are about 11.5 m tall. In a medina the ground is
  almost entirely covered, so a bare-earth product has no exposed ground to anchor
  to and must interpolate under the whole fabric.

This matters for how the benchmark is framed. `h_ob25d` is computed as
`DTM + h - z_base`, so DTM error largely cancels; `h_glo_nd` is `GLO30 - FABDEM`,
where DTM error *is* the signal — consistent with it being the worst source
(`p6.all.h_glo_nd.mae = 5.47 m`). A finding that global height products fail in the
Casbah may in part be a finding that global *terrain* products do.

### Acceptance Criteria

- [x] Run against the P4 parquet, not only the exported viewer payload
- [x] Repeat on the `open` variant (GLO-30) to separate FABDEM's bare-earth
      interpolation from the 30 m sampling limit
- [x] Test whether the district-invariant roughness is DEM noise: compare FABDEM and
      GLO-30 roughness at the same locations, and against ICESat-2 ground photons
- [x] Add a terrain-uncertainty predictor to the R-004 error models, so RQ1
      separates height-product error from terrain error
- [x] State the limit wherever Casbah accuracy is reported: heights there rest on a
      ground surface with 6.6 m validated MAE and no demonstrated building-scale form
- [x] Carry the comparison into P10: VHR stereo at 0.5 m is the only route to a
      ground model that could resolve the terracing (gate G4, ticket C-002)
