# Attribution and Licence Obligations

Outputs inherit the **most restrictive** licence among their inputs. The project
therefore publishes two variants of everything, and the distinction is enforced in code
(`alger3d.export.check_variant`), not by memory:

| Variant | May consume | Licence of the result |
|---|---|---|
| `_open` | open inputs only | ODbL / CC-BY compatible |
| `_research` | everything, including FABDEM and VHR-derived values | CC-BY-NC-SA-4.0, non-commercial |

Source code is MIT (see `LICENSE`). This file covers data.

---

## Required attributions

These strings must appear in the viewer, in the release notes, and in any figure derived
from the corresponding layer.

### Building footprints

> Building footprints © [Overture Maps Foundation](https://overturemaps.org/), available
> under ODbL. Contains OpenStreetMap data © OpenStreetMap contributors, ODbL.

### Building heights

> Building heights from [Google Open Buildings 2.5D Temporal v1](https://sites.research.google/open-buildings/),
> CC-BY-4.0, incorporating OpenStreetMap data under ODbL.

> Building heights from GlobalBuildingAtlas (Technical University of Munich). Check the
> licence text bundled with the distribution before redistributing derived heights.

### Terrain

> Contains modified Copernicus DEM GLO-30 data. © DLR e.V. 2010-2014 and © Airbus
> Defence and Space GmbH 2014-2018, provided under the Copernicus DEM licence.

> **`_research` variant only.** Contains FABDEM v1-0, Hawker, L., Uhe, P., Paulo, L.,
> Sosa, J., Savage, J., Sampson, C., Neal, J. (2022), *A 30 m global map of elevation
> with forests and buildings removed*, Environmental Research Letters.
> **CC-BY-NC-SA-4.0 — non-commercial use only.** Any product containing FABDEM-derived
> values is `_research` and inherits this restriction.

### Optical and LiDAR

> Contains modified Copernicus Sentinel-2 data (2025).

> ICESat-2 ATL03/ATL08 data courtesy of NASA/NSIDC.

### SAR

> Contains modified Copernicus Sentinel-1 data (2017-2026). Interferograms processed with
> ASF HyP3; time series with MintPy.

### Street-level imagery

> Storey counts derived from imagery on [Mapillary](https://www.mapillary.com/)
> (CC-BY-SA-4.0), [Panoramax](https://panoramax.fr/), KartaView and
> [Wikimedia Commons](https://commons.wikimedia.org/).

Only image **identifiers, URLs, capture metadata and licences** are stored in this
repository. No image file is redistributed. Individual Commons images carry their own
licences, which must be read from the file page before an image is cited as evidence.

### Very-high-resolution stereo (Track C)

> **`_research` variant only.** Derived from Pléiades / Pléiades Neo imagery provided by
> ESA under a Third Party Missions agreement. Only derived products (DSM, DTM and
> heights) are published. Raw imagery is never redistributed and never leaves
> `data/00_raw/vhr/`.

---

## What is *not* a source

**Google Earth and Google Maps.** Their terms forbid deriving data from their imagery.
They may be opened for a visual sanity check and may never be recorded as evidence or
entered in `data/manifest.csv`. `alger3d.manifest.register` refuses them outright, and a
parameterised test covers the spellings people actually use (ADR-0003).

---

## Keeping this file honest

`data/manifest.csv` is the machine-readable record: every raw file with its source, URL,
version, licence, licence class, checksum and retrieval time. This document is the
human-readable obligation list derived from it.

When a new source is added:

1. Register it with `alger3d.manifest.register`, giving a correct `licence_class`.
2. Declare that class in `config/config.yaml` under `sources:`.
3. Add the required attribution string here.
4. If it is not `open`, add its output column to `alger3d.export.SOURCE_LICENCE_CLASS` so
   the `_open` variant refuses to carry it.

Step 4 is what turns a documentation promise into a build failure.
