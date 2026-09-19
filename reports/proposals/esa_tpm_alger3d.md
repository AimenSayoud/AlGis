# ESA Third Party Missions (TPM) Scientific Research Proposal

**Project Title:** ALGER-3D: High-Resolution 3D Urban Reconstruction and Morphological Slope Diagnostics in Dense Mediterranean Topography  
**Applicant:** ALGER-3D Consortium (Remote-Sensing & Geomatics Research Group)  
**Target Mechanism:** ESA Earthnet Programme — Category-1 Scientific Data Application (Third Party Missions)  
**Requested Sensor / Product:** Pléiades-1A/1B (or Pléiades Neo) High-Resolution Tri-Stereo Archive Imagery (Panchromatic 0.5m / Multispectral 2.0m)  
**Area of Interest (AOI):** Algiers Central Coastal Amphitheatre (Casbah, Bab El Oued, Telemly) — $1.89\text{ km}^2$ core AOI within standard $100\text{ km}^2$ order footprint ($36.76^\circ\text{N} - 36.81^\circ\text{N}$, $3.03^\circ\text{E} - 3.08^\circ\text{E}$).  
**Submission Date:** September 2026  
**Status:** Submitted to ESA Earthnet TPM Portal (Evaluation Window: 6–9 weeks; Expected Decision: Q4 2026)

---

## 1. Executive Summary & Scientific Rationale

Dense, topographically complex historic cities across North Africa and the Mediterranean basin present severe challenges to spaceborne urban mapping. In Algiers, three adjacent urban morphologies exist across steep terrain:
1. **The UNESCO Casbah:** dense vernacular fabric, party-wall medina blocks ($W_{\text{gap}} < 2\text{ m}$), extreme slopes ($>15^\circ$ to $30^\circ$).
2. **Bab El Oued:** colonial-era Haussmannian perimeter blocks ($W_{\text{gap}} \sim 10\text{ m}$).
3. **Telemly:** modernist terraced and stepped hillside towers.

Currently, global open 2.5D building height datasets (e.g., Google Open Buildings 2.5D Temporal, GBA, GLO-30 nDSM) exhibit significant error inflation on steep terrain and narrow street canyons due to facade layover, shadowing, and terrain smearing. To rigorously diagnose and calibrate open spaceborne height extraction, this project requests archive tri-stereo Pléiades VHR imagery.

---

## 2. Research Questions (RQ1 – RQ4)

The requested VHR stereo collection directly drives the four core research questions of ALGER-3D:

* **RQ1 — Physical and Morphological Error Drivers:** How do terrain slope ($\beta$), street-canyon aspect ratio ($H/W$), building compactness ($C$), and shared-wall ratio ($S_{\text{wall}}$) quantitatively scale vertical height error across spaceborne optical and radar models?
* **RQ2 — Conflation and Medina Footprint Delineation:** How can 0.5m VHR panchromatic imagery resolve the merged block problem in dense medina fabrics, separating unified cadastral roof blocks into structurally discrete historical parcels?
* **RQ3 — Multi-Source Height Ensembling under Topographic Stress:** Can an adaptive Bayesian or variance-weighted ensemble of heterogeneous spaceborne sources (Google 2.5D, GLO-30, GBA, OSM storeys) match sub-meter VHR stereo photogrammetry without requiring in-situ surveyor campaigns?
* **RQ4 — 3D Structural Deformation & InSAR Geocoding:** How does substituting a 0.5m VHR photogrammetric DSM into Sentinel-1 / Envisat InSAR processing (SBAS / PS-InSAR via MintPy) mitigate phase unwrapping errors and geometrical layover distortion on the unstable Telemly slopes?

---

## 3. Technical Methodology & Open-Source Processing Pipelines

The requested tri-stereo Pléiades scenes will be processed entirely through reproducible, open-source photogrammetric and geospatial pipelines:

```
Pléiades Tri-Stereo Archive (Forward, Nadir, Backward)
                        │
                        ▼
       [CARS Pipeline — CNES Open Source]
       - Disparity estimation (Pandora)
       - 3D point cloud triangulation
       - Epipolar resampling & fusion
                        │
                        ▼
            0.5 m VHR Normalized DSM
                        │
         ┌──────────────┴──────────────┐
         ▼                             ▼
 [Bulldozer DTM Extraction]    [ICESat-2 Co-Registration]
 - Morphological slope filter   - Nuth & Kääb 3D co-registration
 - Large medina block removal   - ATL03 high-confidence photons
 - Bare-earth ground surface    - EGM2008 datum validation
         │                             │
         └──────────────┬──────────────┘
                        ▼
           Validated 0.5 m Reference DTM / DSM
                        │
                        ▼
       LoD1 / LoD2 CityJSON Building Heights & RQ1 Diagnostics
```

1. **Stereo Reconstruction (CARS):**
   The CNES 3D Reconstruction from Space pipeline (CARS) will process the along-track tri-stereo triplet (forward, nadir, backward), producing dense 0.5m digital surface models (DSM). Tri-stereo geometry eliminates occlusions within narrow north-facing Casbah alleyways that dual-stereo pairs miss.
2. **Terrain DTM Filtering (Bulldozer):**
   The CNES Bulldozer framework will separate non-ground structures from the ground surface. Filtering kernels will be tuned explicitly to distinguish large contiguous Casbah roof blocks from genuine terrain breaks.
3. **Co-Registration & Independent Spaceborne Reference:**
   All photogrammetric surfaces will be co-registered using the Nuth & Kääb (2011) algorithm against Copernicus GLO-30 on stable low-slope areas, and independently validated against NASA ICESat-2 (ATL03/ATL08) geodetic photon profiles in the EGM2008 vertical datum (`EPSG:3855`).

---

## 4. Requested Data Specifications & Minimum Order Area

* **Sensor:** Pléiades-1A/1B Tri-Stereo or Pléiades Neo 30cm Tri-Stereo
* **Acquisition Mode:** Along-track tri-stereo (angles: forward $\sim -15^\circ$, nadir $\sim 0^\circ$, backward $\sim +15^\circ$)
* **Base Footprint:** $100\text{ km}^2$ minimum order envelope centered on the Bay of Algiers:
  - Longitude: $3.00^\circ\text{E}$ to $3.12^\circ\text{E}$
  - Latitude: $36.73^\circ\text{N}$ to $36.83^\circ\text{N}$
* **Archive Period:** Cloud cover $< 10\%$, acquired between 2020 and 2024.

---

## 5. Output Policy & Licensing Compliance

In strict compliance with ESA Third Party Missions Category-1 terms and Airbus DS End User License Agreements (EULA):
* **Strict Non-Redistribution of Raw Data:** The raw Pléiades imagery and stereo pairs will reside strictly on secure local encrypted research storage (`data/00_raw/vhr/`). Raw raster assets will **never** be pushed to GitHub, mirrored, or redistributed.
* **Derived Products Only:** Only derived, synthesized scientific products will be released openly or in research publications:
  - Anonymized building height accuracy metrics and error models (CSV/Parquet).
  - Open LoD1/LoD2 CityJSON geometric models generated under open research license.
  - Scientific publication figures, regression diagnostic plots, and validation tables.

---

## 6. Project Timeline & Operational Milestones

* **Month 1 (M3):** Proposal submission via ESA Earthnet portal; formal registration.
* **Month 2–3 (M4):** ESA Scientific Review and technical feasibility assessment (6–9 week window).
* **Month 4 (M4–M5):** Data delivery; ingestion into `data/00_raw/vhr/`; CARS stereo processing & Bulldozer DTM generation.
* **Month 5 (M5):** ICESat-2 ATL03 co-registration; validation against street-level reference sample ($n=70$); fitting of final high-power RQ1 multivariate error models.
* **Month 6 (M5):** Final ESA project reporting; publication of findings in open-access remote sensing literature.
