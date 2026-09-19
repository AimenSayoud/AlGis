# ALGIS — QGIS Area of Interest (AOI) Verification Workspace

This directory contains the ready-to-open QGIS project and GIS layers for visually inspecting the **ALGER-3D** study area and district boundaries against high-resolution satellite imagery and OpenStreetMap.

---

## Quick Start in QGIS

1. **Launch QGIS** on your Mac.
2. Open the project file:
   - Double-click [`AlGis_AOI_Review.qgs`](AlGis_AOI_Review.qgs), or
   - From QGIS: `Project` → `Open...` → select `AlGis_AOI_Review.qgs`.

---

## Layers Pre-Configured in the Project

The project is pre-styled and arranged in the following order:

| Layer Name | Type | Source | Purpose & Styling |
|---|---|---|---|
| **AOI Outer Boundary** | Vector (Polygon) | `aoi.geojson` | **Bold Crimson Outline** (transparent fill) representing the overall study area perimeter (1.89 km²). |
| **District Strata** | Vector (Polygon) | `districts.geojson` | Categorized with 45% transparency and distinct boundary colors: <br>• **Bab El Oued**: Coastal teal (`#20B2AA`) <br>• **Casbah**: Ottoman terracotta (`#E76F51`) <br>• **Telemly**: Hillside olive green (`#588157`) |
| **Google Satellite Basemap** | Raster (XYZ Tiles) | Google Satellite | High-resolution satellite orthophotography streamed live in the background. |
| **OpenStreetMap Standard** | Raster (XYZ Tiles) | OSM Standard | Street names, landmarks, and administrative boundaries (unchecked by default). |

---

## Strata Geometry Details

All geometries are defined in **WGS84 (`EPSG:4326`)** and projected locally into **UTM 31N (`EPSG:32631`)**:

- **Total AOI Area**: **1.893 km²** (strictly within the planned `[1.0, 2.5] km²` window).
- **Strata Breakdown**:
  - **Bab El Oued**: ~0.592 km² (59.2 ha) — coastal colonial flat grid.
  - **Casbah**: ~0.451 km² (45.1 ha) — historic Ottoman medina on steep slope.
  - **Telemly**: ~0.851 km² (85.1 ha) — hillside residential boulevard and stepped terraces.
- **Topological Integrity**: The 3 district polygons share identical vertex coordinates along their shared borders; there are **0 gaps** and **0 overlaps** (0.000% symmetric difference).

---

## How to Adjust or Edit the Boundaries (Optional)

If you wish to tweak or modify any corner in QGIS:
1. Select the `District Strata` layer in the QGIS Layers panel.
2. Click **Toggle Editing** (`Ctrl+E` or pencil icon).
3. Use the **Vertex Tool** to adjust nodes or snap to streets/ridges.
4. Export or overwrite `gis/districts.geojson` and `data/00_raw/aoi/districts.geojson`.
5. Update `aoi.geojson` with the unified outer boundary.
