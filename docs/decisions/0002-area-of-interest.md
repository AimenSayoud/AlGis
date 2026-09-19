# ADR-0002: The area of interest is frozen at the end of P0

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P0
- **Deciders:** Aymen

## Context

The research question compares three contrasting urban fabrics within one continuous
transect: Bab El Oued (colonial and modern, near sea level), the Casbah (historic medina,
contiguous houses, alleys 1.5-3 m wide, steep) and Telemly (modern buildings on steep
ground). The contrast between strata is the instrument; if the boundary moves after
results exist, every per-district metric silently changes meaning.

An area of interest that drifts also invalidates downloaded extents, cached tiles and the
reference draw, which is stratified by district.

## Decision

Draw one polygon of **1.0-2.5 km²** covering the three strata, over OSM and a Sentinel-2
true-colour composite. Save it as `data/00_raw/aoi/aoi.geojson` with the strata in
`data/00_raw/aoi/districts.geojson` (column `district`). Use a 300 m processing buffer so
edge buildings see their neighbours, and report only on the unbuffered area.

**Freeze both at the end of P0.** Changing either afterwards requires a superseding ADR
stating what changed, why, and which published numbers are invalidated.

Both files are committed — they are the only vector data in `data/` that is.

### Frozen Coordinates (2026-09-19)

- **Total AOI Area:** 1.893 km² (`EPSG:32631`)
- **Bounding Box (WGS84):** West 3.0488° E, South 36.7725° N, East 3.0628° E, North 36.7958° N
- **District Strata Breakdown:**
  - `bab_el_oued`: 0.592 km² (59.2 ha) — coastal colonial grid (~0–30 m EGM2008)
  - `casbah`: 0.451 km² (45.1 ha) — historic Ottoman medina on steep slope (~20–115 m EGM2008)
  - `telemly`: 0.851 km² (85.1 ha) — hillside residential boulevard (~60–160 m EGM2008)
- **Topological Invariant:** Symmetric difference between AOI and union of districts is 0.000% (watertight tiling).

## Consequences

- `alger3d.aoi.validate_aoi` fails the phase if the area falls outside the planned range,
  if the AOI is multi-part, or if the districts do not tile it to within 1 %.
- Every download extent, tile set and reference draw derives from these two files, so
  re-running P1 after a change is a full re-download.
- Buildings are assigned to a district by **representative point**, not centroid: a
  concave Casbah block's centroid can fall in its own courtyard, outside the polygon and
  inside the neighbouring stratum.

## Alternatives considered

| Option | Why not |
|---|---|
| A larger area, 5-10 km² | Download volumes and the P6a manual review both scale linearly; the contrast, not the size, carries the result |
| Three disjoint polygons, one per stratum | A continuous transect lets terrain and fabric vary together, which is the point |
| Administrative boundaries | They do not follow the urban-fabric change, which is what is being tested |

## Verification

`pytest tests/test_aoi.py`, and the P0 notebook's QA cell, which writes
`p0.aoi.area_km2` and the per-district areas to the registry.
