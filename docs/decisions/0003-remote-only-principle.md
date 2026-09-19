# ADR-0003: The project is remote-only, and Google is never a data source

- **Status:** accepted
- **Date:** 2026-09-19
- **Phase:** P0
- **Deciders:** Aymen

## Context

The owner cannot travel to Algiers, operate drones there, take photographs on site, or
approach Algerian institutions for data. This is a binding constraint on the project, not
a preference. The methodology must be publishable *because* of it, not in spite of it.

Separately, Google Earth and Google Maps show the area at high resolution. Their terms
forbid deriving data from that imagery. The temptation to "just check a height in Google
Earth" during a 120-building review is real, and would quietly contaminate the reference
sample that every accuracy claim rests on.

## Decision

Every input comes from one of: satellite archives and processing services (Copernicus
Data Space Ecosystem, Google Earth Engine, ASF/HyP3, NASA Earthdata, ESA Third Party
Missions), open repositories (Overture, OSM, GlobalBuildingAtlas, Google Open Buildings),
openly licensed street-level platforms (Mapillary, Panoramax, KartaView, Wikimedia
Commons), or published algorithms and open-source code.

**Google Earth may be opened for visual sanity checks and may never be recorded as
evidence.** `alger3d.manifest.register` refuses any source whose name contains "Google
Earth", "Google Maps" or "Google Satellite".

Fieldwork, drones, own photographs and requests to Algerian bodies are out of scope.

## Consequences

- The ground-truth reference is built from photographs other people published. Coverage
  follows drivable and walkable routes — precisely what Casbah alleys are not. This bias
  is **measured and reported** (`alger3d.streetlevel.coverage_bias`), not assumed away.
  It is risk R6, the one most likely to weaken the headline result.
- Buildings with no usable imagery stay NaN. A neighbour's storey count is never
  substituted, however tempting on a nearly identical terrace.
- VHR stereo (Track C) becomes the only route to a dense, unbiased height reference,
  which is why the ESA TPM proposal is on the critical path from week 2.
- Reproducibility improves: anyone with the same accounts can rebuild everything.

## Alternatives considered

| Option | Why not |
|---|---|
| Commission local photography | Excluded by the owner's constraint |
| Use Google Earth for the reference only | Violates its terms and makes the reference unpublishable and unreproducible |
| Drop the accuracy assessment | An unvalidated 3D model is a picture, not a result |

## Verification

`pytest tests/test_manifest.py::test_google_imagery_can_never_be_registered_as_data`,
which is parameterised over the spellings people actually use.
