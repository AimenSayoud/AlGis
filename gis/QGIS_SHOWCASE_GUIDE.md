# ALGER-3D QGIS Master Showcase — User Guide

Welcome to the **ALGER-3D Master Showcase**. This turnkey QGIS environment brings together all 3D building models, urban morphometrics, satellite datasets, multi-temporal height changes, and terrain models produced for Algiers (Casbah, Bab El Oued, and Telemly).

---

## 🚀 Quick Start (Opening the Project)

1. Open **QGIS** (version 3.22, 3.28, or later).
2. Double-click or open the project file:
   ```text
   /Users/aymen/Documents/ALgiers/gis/ALGER3D_Showcase.qgs
   ```
3. The project automatically loads all vector layers from `ALGER3D_Showcase.gpkg` and rasters from `gis/rasters/` with **zero missing layer prompts**.

---

## 🏛️ Layer Organization & Viewing Modes

The project is structured into 6 clear hierarchical groups in the **Layers Panel**:

### 1. `01_3D_Buildings_and_Models`
This group holds the core ALGER-3D building ensemble (2,645 buildings):
- **`Alger3D Buildings (Height Ensemble - 3D Ready)`** *(Default ON)*:
  - **Symbology**: Graduated Viridis color ramp based on `h_ens` ($0\text{--}6\,\text{m}$, $6\text{--}12\,\text{m}$, $12\text{--}18\,\text{m}$, $18\text{--}25\,\text{m}$, $25+\,\text{m}$).
  - **3D Ready**: Pre-configured with native extrusion height `= h_ens` for 3D navigation.
- **`Alger3D Buildings (Medina Party Walls)`**:
  - Highlights medina physical architecture: standalone structures ($0\%$) vs dense medina party-wall fabric ($>60\%$ shared walls in the Casbah).
- **`Alger3D Buildings (Sentinel-2 Roof Tint)`**:
  - True-colour rooftop reflectance extracted directly from cloud-free Sentinel-2 summer composite.
- **`Alger3D Buildings (2016–2023 Height Change)`**:
  - Highlights buildings with verified vertical growth ($\Delta h \ge 3\,\text{m}$, `flag_growth = 1`) between 2016 and 2023.

### 2. `02_Urban_Infrastructure_and_Footprints`
- **`OpenStreetMap Streets Network`**: Complete street hierarchy across the Casbah alleys and boulevards.
- **`Raw Overture Footprints (4,442)`**: Baseline building footprints before conflation and clipping.
- **`OpenStreetMap Buildings`**: Overpass OSM building footprints and tagged levels.

### 3. `03_Administrative_and_Study_Area`
- **`Research AOI Boundary (1.89 km²)`**: Golden dashed research boundary.
- **`Research Districts`**: Translucent footprints for the **Casbah** (historic medina), **Bab El Oued** (colonial grid), and **Telemly** (forested terrace slopes).
- **`Official Communes` & `Wilaya 16`**: Regional Algiers administrative context.

### 4. `04_Elevation_and_Terrain_Rasters`
- **`FABDEM Hillshade (Shaded Relief 315°)`**: 30 m bare-earth terrain relief, revealing the steep coastal escarpment rising to Telemly and the Citadel.
- **`FABDEM Bare-Earth DTM (30m)`**: Topographic bare-earth elevations ($0\,\text{m}$ sea level to $125\,\text{m}$).
- **`Copernicus GLO-30 DSM (30m)`**: Surface elevation including canopy and structures.
- **`nDSM Normalized Canopy Height`**: Difference surface (`GLO-30 DSM − FABDEM DTM`).

### 5. `05_Spaceborne_1m_Heights_and_Satellite`
- **`Google Open Buildings 2.5D (2023 Height 1m)`**: 1 m spaceborne height surface.
- **`Google Open Buildings 2.5D (2016 Height 1m)`**: 2016 baseline height surface.
- **`Google 2.5D Height Delta (2016–2023 1m)`**: High-resolution vertical construction/change map.
- **`Sentinel-2 Summer True-Colour RGB (10m)`**: True natural-colour cloud-free satellite imagery.

### 6. `06_Web_Basemaps`
- **`Google Satellite Hybrid`** *(Default ON)*: High-resolution aerial backdrop.
- **`OpenStreetMap Standard`**: Vector cartographic map.
- **`CartoDB Dark Matter`**: Minimalist dark theme that makes 3D building extrusions glow.

---

## 🌐 How to Enable 3D Map View in QGIS

1. In the top menu bar, click:
   ```text
   View → 3D Map Views → New 3D Map View
   ```
2. A separate 3D rendering window will appear.
3. Click the **Options / Configuration icon (wrench/gear)** at the top of the 3D canvas:
   - Under **Terrain**, set Type to: `DEM (Raster Layer)`
   - Select Layer: `FABDEM Bare-Earth DTM (30m)`
   - Set **Vertical Scale**: `1.0` (or `1.2` for enhanced slope perception)
   - Under **Resolution**, set Tile resolution to `256 px` or `512 px`
4. **Navigation in 3D**:
   - **Rotate / Tilt**: Hold `Shift` + Left Mouse Drag (or click and drag with Middle Mouse / Scroll Wheel).
   - **Pan**: Left Mouse Drag.
   - **Zoom**: Scroll Wheel.
5. Watch the Casbah, Bab El Oued, and Telemly extrude into true LoD1 3D solids standing on the realistic hillside terrain!

---

## 📊 Inspecting Building Attributes

Use the **Identify Feature** tool (`Ctrl+Shift+I` or `Cmd+Shift+I`) to click any building:
- `h_ens`: Height ensemble estimate (m)
- `h_sd`: Height uncertainty / standard deviation (m)
- `z_base` & `z_roof`: Ground base elevation and roof elevation in EGM2008 datum (m)
- `shared_wall_ratio`: Fraction of perimeter shared with touching neighbours ($0.0\text{--}1.0$)
- `w_gap`: Estimated street-canyon gap (m)
- `dh_2016_2023`: Height change between 2016 and 2023 (m)
- `h_ob25d`, `h_gba`, `h_glo_nd`, `h_osm`: Individual source estimates
