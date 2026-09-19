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
| **Wilaya 16 - Alger** | Vector (Polygon) | `16-alger_wilaya.geojson` | **Blue Dashed Boundary** representing the entire official Wilaya 16 (768.8 km²) from [`fr33dz/Algeria-geojson`](https://github.com/fr33dz/Algeria-geojson). |
| **Official Communes** | Vector (Polygon) | `official_communes.geojson` | Official ADM3 municipal boundaries from geoBoundaries with 40% fill: <br>• **Bab El Oued** (`1.23 km²`): Coastal teal (`#20B2AA`) <br>• **Casbah** (`1.11 km²`): Ottoman terracotta (`#E76F51`) <br>• **Alger Centre** (`3.85 km²`): Hillside olive green (`#588157`) |
| **Google Satellite Basemap** | Raster (XYZ Tiles) | Google Satellite | High-resolution satellite orthophotography streamed live in the background. |
| **OpenStreetMap Standard** | Raster (XYZ Tiles) | OSM Standard | Street names, landmarks, and administrative boundaries (unchecked by default). |

---

## Administrative Boundary Analysis & AOI Scope

1. **Wilaya-Level (`16-alger_wilaya.geojson`)**:
   - Directly ingested from `https://github.com/fr33dz/Algeria-geojson` (file `wilayas/16-alger.geojson`).
   - Area: **768.8 km²** across the entire province of Algiers (spanning from Zeralda to Reghaia).
   - *Consideration*: Covering all 768 km² with dense 3D LOD1 building extraction involves ~400,000+ structures and exceeds the local laptop benchmark design (`config.yaml: max_area_km2: 2.5`).

2. **Official Historic Core Communes (`official_communes.geojson`)**:
   - Exact official administrative polygons (geoBoundaries ADM3):
     - **Casbah**: **1.105 km²** (110.5 ha)
     - **Bab El Oued**: **1.232 km²** (123.2 ha)
     - **Alger Centre** (including Telemly): **3.847 km²** (384.7 ha)
   - **Combined Casbah + Bab El Oued**: **2.337 km²** (matches the planned `1.0–2.5 km²` transect design perfectly).
   - **Combined Casbah + Bab El Oued + Alger Centre**: **6.184 km²**.

---

## How to Inspect and Select Your AOI in QGIS

1. Open `gis/AlGis_AOI_Review.qgs` in QGIS.
2. Zoom in to observe the official commune borders superimposed on Google Satellite imagery.
3. Confirm whether you prefer:
   - **Option A (Recommended for Local Compute & Research Scope)**: The official core communes **Casbah + Bab El Oued** (`2.34 km²`), which fits within local compute resources and the project plan bounds.
   - **Option B (Full Wilaya Macro-Scale)**: The entire **Wilaya 16** (`768.8 km²`), which will require cloud batch execution.
