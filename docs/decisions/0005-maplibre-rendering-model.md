# ADR-0005: MapLibre extrudes from base 0 with its own basement; CityJSON is authoritative

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P4 / P7
- **Deciders:** Aymen

## Context

On steep ground, "the height of a building" stops being a single number. A 20 m footprint
on a 25 % slope spans 5 m of terrain; a Telemly block can span far more. Two different
things are then needed:

1. an **authoritative model** — where the building actually is, in absolute terms;
2. a **renderable model** — numbers that make a specific renderer draw it correctly.

Conflating them produces buildings that float, sink, or sit correctly in the viewer while
being wrong in the data.

MapLibre's `fill-extrusion` layer, with terrain enabled, samples terrain at the polygon
**centroid**. It places the extrusion top at `terrain(centroid) + height`. When
`fill-extrusion-base` is 0 or less, it extends the bottom 10 m below that terrain — an
automatic basement that hides the gap under a downhill façade. Negative bases are clamped
to 0, so passing one has no effect at all.

## Decision

**CityJSON is the authoritative geometry.** Each building is an LoD1 solid from absolute
`z_base` to absolute `z_roof` in EPSG:32631 with EGM2008 heights, carrying Ground, Wall
and Roof semantics.

**The viewer is a derived product.** It receives

```
render_h = z_roof − z_ground_centroid        (fill-extrusion-height)
fill-extrusion-base = 0                       (keeps MapLibre's 10 m basement)
```

`z_ground_centroid` must come from **the same DEM that generated the terrain tiles**, or
every building floats by the difference between the two models.

Negative bases are never passed. Buildings whose downhill terrain drop exceeds 10 m are
flagged `flag_basement_exceeded`, listed, and styled distinctly. They render with a gap;
they are modelled exactly in CityJSON. This is reported, not hidden.

## Consequences

- `render_h` is a rendering artefact and is labelled as such in the data dictionary. No
  analysis ever uses it.
- The terrain tiles and `z_ground_centroid` are coupled: changing the DEM used for one
  requires regenerating the other, which `M-001`'s acceptance criteria state explicitly.
- The flagged buildings become a reported statistic per district — a measure of how badly
  the one-height-per-building abstraction fits this terrain.
- A renderer with different extrusion semantics (CesiumJS, three.js) needs its own
  derivation from CityJSON, not a reuse of `render_h`.

## Alternatives considered

| Option | Why not |
|---|---|
| Pass a negative `fill-extrusion-base` for the downhill drop | MapLibre clamps it to 0; the correction silently disappears |
| Split each footprint into terrain-following parts | Changes the unit of analysis; heights would no longer be per building |
| Extrude from `z_base` and accept floating buildings | Visibly wrong, and wrong in the direction that matters most on slopes |

## Verification

`pytest tests/test_heights.py` — in particular
`test_maplibre_render_height_puts_the_roof_back_where_it_belongs`,
`test_render_height_never_returns_a_negative_base`, and the P7 visual checklist
(screenshots of the ten steepest buildings, ten Casbah blocks, ten random, and every
flagged building).
