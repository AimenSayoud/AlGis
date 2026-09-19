#!/usr/bin/env python3
"""Export all ALGER-3D models, rasters, and vectors into a turnkey QGIS Showcase.

Guarantees 100% flawless positioning over Algiers (Casbah, Bab El Oued, Telemly)
by using EPSG:3857 (Web Mercator) as the unified canvas and native layer CRS,
matching Google Satellite, OpenStreetMap, and CartoDB basemaps with ZERO offset.
"""

import contextlib
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from osgeo import gdal
from rasterio.warp import Resampling, calculate_default_transform, reproject
from shapely.geometry import LineString, Polygon

CRS_TARGET = "EPSG:3857"
ROOT = Path(__file__).resolve().parent.parent
GIS_DIR = ROOT / "gis"
RASTER_DIR = GIS_DIR / "rasters"
GPKG_PATH = GIS_DIR / "ALGER3D_Showcase.gpkg"
QGS_PATH = GIS_DIR / "ALGER3D_Showcase.qgs"

RASTER_DIR.mkdir(parents=True, exist_ok=True)


def warp_to_3857(src_path: Path, dst_path: Path, resampling=Resampling.bilinear, is_rgb=False):
    """Warp a GeoTIFF to EPSG:3857 with exact bounds and nodata preservation."""
    with rasterio.open(src_path) as src:
        transform, width, height = calculate_default_transform(
            src.crs, CRS_TARGET, src.width, src.height, *src.bounds
        )
        kwargs = src.meta.copy()
        kwargs.update(
            {
                "crs": CRS_TARGET,
                "transform": transform,
                "width": width,
                "height": height,
            }
        )
        with rasterio.open(dst_path, "w", **kwargs) as dst:
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src.transform,
                    src_crs=src.crs,
                    dst_transform=transform,
                    dst_crs=CRS_TARGET,
                    resampling=resampling,
                )


def export_rasters():
    print("-> Processing rasters warped to EPSG:3857 (Algiers positioning)...")

    # 1. FABDEM DTM & Hillshade in 3857
    dtm_src = ROOT / "data/01_interim/dtm_fabdem.tif"
    dtm_dst = RASTER_DIR / "fabdem_dtm_3857.tif"
    warp_to_3857(dtm_src, dtm_dst, resampling=Resampling.bilinear)

    hillshade_dst = RASTER_DIR / "fabdem_hillshade_3857.tif"
    gdal.DEMProcessing(
        str(hillshade_dst),
        str(dtm_dst),
        "hillshade",
        zFactor=1.0,
        azimuth=315.0,
        altitude=45.0,
        computeEdges=True,
    )
    print("   [OK] Generated fabdem_dtm_3857.tif & fabdem_hillshade_3857.tif")

    # 2. GLO-30 DSM in 3857
    dsm_src = ROOT / "data/01_interim/dsm_glo30.tif"
    dsm_dst = RASTER_DIR / "glo30_dsm_3857.tif"
    warp_to_3857(dsm_src, dsm_dst, resampling=Resampling.bilinear)
    print("   [OK] Generated glo30_dsm_3857.tif")

    # 3. nDSM (GLO-30 DSM minus FABDEM DTM) in 3857
    ndsm_dst = RASTER_DIR / "ndsm_surface_3857.tif"
    with rasterio.open(dtm_dst) as dtm_r, rasterio.open(dsm_dst) as dsm_r:
        dtm_arr = dtm_r.read(1)
        dsm_resampled = np.empty_like(dtm_arr)
        reproject(
            source=rasterio.band(dsm_r, 1),
            destination=dsm_resampled,
            src_transform=dsm_r.transform,
            src_crs=dsm_r.crs,
            dst_transform=dtm_r.transform,
            dst_crs=dtm_r.crs,
            resampling=Resampling.bilinear,
        )
        ndsm = np.where(
            (dtm_arr != dtm_r.nodata) & (dsm_resampled != dsm_r.nodata),
            np.clip(dsm_resampled - dtm_arr, -10.0, 100.0),
            -9999.0,
        ).astype(np.float32)

        meta = dtm_r.meta.copy()
        meta.update(dtype=rasterio.float32, nodata=-9999.0, count=1)
        with rasterio.open(ndsm_dst, "w", **meta) as dst:
            dst.write(ndsm, 1)
    print("   [OK] Generated ndsm_surface_3857.tif")

    # 4. Google 2.5D Heights (2023, 2016, Diff) in 3857
    ob23_src = ROOT / "data/01_interim/ob25d_2023.tif"
    ob16_src = ROOT / "data/01_interim/ob25d_2016.tif"

    h23_utm_tmp = RASTER_DIR / "temp_h23_utm.tif"
    with rasterio.open(ob23_src) as src23:
        p23 = src23.read(1)
        h23 = src23.read(2)
        meta = src23.meta.copy()
        meta.update(count=1, dtype=rasterio.float32, nodata=-9999.0)
        h23_m = np.where(p23 >= 0.3, h23, -9999.0).astype(np.float32)
        with rasterio.open(h23_utm_tmp, "w", **meta) as dst:
            dst.write(h23_m, 1)

    warp_to_3857(
        h23_utm_tmp, RASTER_DIR / "google_25d_2023_height_3857.tif", resampling=Resampling.bilinear
    )
    h23_utm_tmp.unlink(missing_ok=True)

    h16_utm_tmp = RASTER_DIR / "temp_h16_utm.tif"
    diff_utm_tmp = RASTER_DIR / "temp_diff_utm.tif"
    with rasterio.open(ob16_src) as src16:
        p16 = src16.read(1)
        h16 = src16.read(2)
        h16_m = np.where(p16 >= 0.3, h16, -9999.0).astype(np.float32)
        with rasterio.open(h16_utm_tmp, "w", **meta) as dst:
            dst.write(h16_m, 1)

        valid = (p23 >= 0.3) | (p16 >= 0.3)
        h_diff = np.where(
            valid,
            np.where(p23 >= 0.3, h23, 0.0) - np.where(p16 >= 0.3, h16, 0.0),
            -9999.0,
        ).astype(np.float32)
        with rasterio.open(diff_utm_tmp, "w", **meta) as dst:
            dst.write(h_diff, 1)

    warp_to_3857(
        h16_utm_tmp, RASTER_DIR / "google_25d_2016_height_3857.tif", resampling=Resampling.bilinear
    )
    warp_to_3857(
        diff_utm_tmp,
        RASTER_DIR / "google_25d_diff_2016_2023_3857.tif",
        resampling=Resampling.bilinear,
    )
    h16_utm_tmp.unlink(missing_ok=True)
    diff_utm_tmp.unlink(missing_ok=True)
    print("   [OK] Generated Google 2.5D height surfaces in 3857 (2016, 2023, Diff)")

    # 5. Sentinel-2 True-Colour RGB in 3857
    s2_src = ROOT / "data/01_interim/s2_composite.tif"
    rgb_utm_tmp = RASTER_DIR / "temp_s2_utm.tif"
    with rasterio.open(s2_src) as src:
        data = src.read()
        rgb = np.zeros(data.shape, dtype=np.uint8)
        for b in range(3):
            band = data[b]
            scaled = np.clip((band / 2200.0) * 255.0, 0, 255).astype(np.uint8)
            scaled[band < 0] = 0
            rgb[b] = scaled
        meta = src.meta.copy()
        meta.update(count=3, dtype=rasterio.uint8, nodata=0)
        with rasterio.open(rgb_utm_tmp, "w", **meta) as dst:
            dst.write(rgb)

    warp_to_3857(
        rgb_utm_tmp,
        RASTER_DIR / "sentinel2_summer_rgb_3857.tif",
        resampling=Resampling.bilinear,
        is_rgb=True,
    )
    rgb_utm_tmp.unlink(missing_ok=True)
    print("   [OK] Generated Sentinel-2 Summer 10m True-Colour RGB in 3857")


def export_vectors():
    print("-> Consolidating vectors into ALGER3D_Showcase.gpkg in EPSG:3857...")
    if GPKG_PATH.exists():
        GPKG_PATH.unlink()

    # 1. Enriched Buildings in 3857
    bld_path = ROOT / "data/02_processed/buildings_enriched_research.parquet"
    gdf_bld = gpd.read_parquet(bld_path).to_crs(CRS_TARGET)
    for col in gdf_bld.columns:
        if gdf_bld[col].dtype == bool:
            gdf_bld[col] = gdf_bld[col].astype(int)
    gdf_bld.to_file(GPKG_PATH, layer="alger3d_buildings", driver="GPKG")
    print(f"   [OK] alger3d_buildings: {len(gdf_bld)} records (EPSG:3857)")

    # 2. Districts in 3857
    districts_path = GIS_DIR / "districts.geojson"
    gdf_districts = gpd.read_file(districts_path).to_crs(CRS_TARGET)
    gdf_districts.to_file(GPKG_PATH, layer="alger3d_districts", driver="GPKG")
    print(f"   [OK] alger3d_districts: {len(gdf_districts)} records (EPSG:3857)")

    # 3. AOI in 3857
    aoi_path = GIS_DIR / "aoi.geojson"
    gdf_aoi = gpd.read_file(aoi_path).to_crs(CRS_TARGET)
    gdf_aoi.to_file(GPKG_PATH, layer="alger3d_aoi", driver="GPKG")
    print("   [OK] alger3d_aoi: 1 record (EPSG:3857)")

    # 4. Raw Overture Footprints in 3857
    overture_path = ROOT / "data/01_interim/overture_buildings.parquet"
    if overture_path.exists():
        gdf_ov = gpd.read_parquet(overture_path).to_crs(CRS_TARGET)
        cols = [
            c
            for c in ["id", "geometry", "height", "num_floors", "class", "subtype"]
            if c in gdf_ov.columns
        ]
        gdf_ov = gdf_ov[cols]
        gdf_ov.to_file(GPKG_PATH, layer="overture_buildings_raw", driver="GPKG")
        print(f"   [OK] overture_buildings_raw: {len(gdf_ov)} records (EPSG:3857)")

    # 5. OSM Streets and Buildings in 3857
    osm_path = ROOT / "data/00_raw/osm/overpass_buildings_streets.json"
    if osm_path.exists():
        with osm_path.open() as f:
            osm_raw = json.load(f)

        street_features = []
        bld_features = []
        for el in osm_raw.get("elements", []):
            tags = el.get("tags", {})
            geom = el.get("geometry", [])
            if len(geom) < 2:
                continue
            coords = [(pt["lon"], pt["lat"]) for pt in geom]
            if "highway" in tags:
                street_features.append(
                    {
                        "osm_id": str(el.get("id")),
                        "highway": str(tags.get("highway")),
                        "name": str(tags.get("name", "")),
                        "surface": str(tags.get("surface", "")),
                        "oneway": str(tags.get("oneway", "")),
                        "geometry": LineString(coords),
                    }
                )
            elif "building" in tags and len(coords) >= 3:
                with contextlib.suppress(Exception):
                    bld_features.append(
                        {
                            "osm_id": str(el.get("id")),
                            "building": str(tags.get("building")),
                            "name": str(tags.get("name", "")),
                            "levels": tags.get("building:levels"),
                            "geometry": Polygon(coords),
                        }
                    )

        if street_features:
            gdf_streets = gpd.GeoDataFrame(street_features, crs="EPSG:4326").to_crs(CRS_TARGET)
            gdf_streets.to_file(GPKG_PATH, layer="osm_streets", driver="GPKG")
            print(f"   [OK] osm_streets: {len(gdf_streets)} records (EPSG:3857)")

        if bld_features:
            gdf_osm_bld = gpd.GeoDataFrame(bld_features, crs="EPSG:4326").to_crs(CRS_TARGET)
            gdf_osm_bld.to_file(GPKG_PATH, layer="osm_buildings", driver="GPKG")
            print(f"   [OK] osm_buildings: {len(gdf_osm_bld)} records (EPSG:3857)")

    # 6. Official Communes & Wilaya in 3857
    communes_path = GIS_DIR / "official_communes.geojson"
    if communes_path.exists():
        gdf_com = gpd.read_file(communes_path).to_crs(CRS_TARGET)
        gdf_com.to_file(GPKG_PATH, layer="official_communes", driver="GPKG")
        print(f"   [OK] official_communes: {len(gdf_com)} records (EPSG:3857)")

    wilaya_path = GIS_DIR / "16-alger_wilaya.geojson"
    if wilaya_path.exists():
        gdf_wil = gpd.read_file(wilaya_path).to_crs(CRS_TARGET)
        gdf_wil.to_file(GPKG_PATH, layer="wilaya_16", driver="GPKG")
        print(f"   [OK] wilaya_16: {len(gdf_wil)} records (EPSG:3857)")


def generate_qgis_project():
    print("-> Generating ALGER3D_Showcase.qgs QGIS master project in EPSG:3857...")

    SRS_3857_XML = """        <spatialrefsys nativeFormat="Wkt">
          <wkt>PROJCRS["WGS 84 / Pseudo-Mercator",BASEGEOGCRS["WGS 84",DATUM["World Geodetic System 1984",ELLIPSOID["WGS 84",6378137,298.257223563,LENGTHUNIT["metre",1]]],PRIMEM["Greenwich",0,ANGLEUNIT["degree",0.0174532925199433]],ID["EPSG",4326]],CONVERSION["Popular Visualisation Pseudo-Mercator",METHOD["Popular Visualisation Pseudo Mercator",ID["EPSG",1024]],PARAMETER["Latitude of natural origin",0,ANGLEUNIT["degree",0.0174532925199433],ID["EPSG",8801]],PARAMETER["Longitude of natural origin",0,ANGLEUNIT["degree",0.0174532925199433],ID["EPSG",8802]],PARAMETER["False easting",0,LENGTHUNIT["metre",1],ID["EPSG",8806]],PARAMETER["False northing",0,LENGTHUNIT["metre",1],ID["EPSG",8807]],ID["EPSG",3857]]</wkt>
          <proj4>+proj=merc +a=6378137 +b=6378137 +lat_ts=0 +lon_0=0 +x_0=0 +y_0=0 +k=1 +units=m +nadgrids=@null +wktext +no_defs</proj4>
          <srsid>3857</srsid>
          <srid>3857</srid>
          <authid>EPSG:3857</authid>
          <description>WGS 84 / Pseudo-Mercator</description>
          <projectionacronym>merc</projectionacronym>
          <ellipsoidacronym>EPSG:7030</ellipsoidacronym>
          <geographicflag>false</geographicflag>
        </spatialrefsys>"""

    qgs_content = f"""<!DOCTYPE qgis PUBLIC 'http://mrcc.com/qgis.dtd' 'SYSTEM'>
<qgis projectname="ALGER-3D Master Showcase — Algiers 3D Models &amp; Urban Morphology" version="3.28.0-Firenze">
  <homePath path=""/>
  <title>ALGER-3D Master Showcase — Algiers 3D Models &amp; Urban Morphology</title>
  <autotransaction active="0"/>
  <evaluateDefaultValues active="0"/>
  <trust active="0"/>
  <projectCrs>
{SRS_3857_XML}
  </projectCrs>

  <layer-tree-group>
    <customproperties><Option/></customproperties>

    <!-- Group 1: 3D Models & Ensembles -->
    <layer-tree-group checked="Qt::Checked" expanded="1" name="01_3D_Buildings_and_Models">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="alger3d_buildings_height" name="Alger3D Buildings (Height Ensemble - 3D Ready)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_buildings">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="alger3d_buildings_morpho" name="Alger3D Buildings (Medina Party Walls)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_buildings">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="alger3d_buildings_roof" name="Alger3D Buildings (Sentinel-2 Roof Tint)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_buildings">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="alger3d_buildings_change" name="Alger3D Buildings (2016-2023 Height Change)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_buildings">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

    <!-- Group 2: Urban Infrastructure & Base Footprints -->
    <layer-tree-group checked="Qt::Checked" expanded="1" name="02_Urban_Infrastructure_and_Footprints">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="osm_streets" name="OpenStreetMap Streets Network" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=osm_streets">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="overture_buildings_raw" name="Raw Overture Footprints (4,442)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=overture_buildings_raw">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="osm_buildings" name="OpenStreetMap Buildings" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=osm_buildings">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

    <!-- Group 3: Administrative & Study Area -->
    <layer-tree-group checked="Qt::Checked" expanded="1" name="03_Administrative_and_Study_Area">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="alger3d_aoi" name="Research AOI Boundary (1.89 km2)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_aoi">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="alger3d_districts" name="Research Districts (Casbah, Bab El Oued, Telemly)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=alger3d_districts">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="official_communes" name="Official Communes" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=official_communes">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="wilaya_16" name="Wilaya 16 (Province 768 km2)" providerKey="ogr" source="./ALGER3D_Showcase.gpkg|layername=wilaya_16">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

    <!-- Group 4: Elevation & Terrain Rasters -->
    <layer-tree-group checked="Qt::Checked" expanded="1" name="04_Elevation_and_Terrain_Rasters">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="fabdem_hillshade" name="FABDEM Hillshade (Shaded Relief 315°)" providerKey="gdal" source="./rasters/fabdem_hillshade_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="fabdem_dtm" name="FABDEM Bare-Earth DTM (30m)" providerKey="gdal" source="./rasters/fabdem_dtm_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="glo30_dsm" name="Copernicus GLO-30 DSM (30m)" providerKey="gdal" source="./rasters/glo30_dsm_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="ndsm_surface" name="nDSM Normalized Canopy Height (DSM - DTM)" providerKey="gdal" source="./rasters/ndsm_surface_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

    <!-- Group 5: Spaceborne 1m Heights & Sentinel-2 -->
    <layer-tree-group checked="Qt::Unchecked" expanded="0" name="05_Spaceborne_1m_Heights_and_Satellite">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="google_25d_2023" name="Google Open Buildings 2.5D (2023 Height 1m)" providerKey="gdal" source="./rasters/google_25d_2023_height_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="google_25d_2016" name="Google Open Buildings 2.5D (2016 Height 1m)" providerKey="gdal" source="./rasters/google_25d_2016_height_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="google_25d_diff" name="Google 2.5D Height Delta (2016-2023 1m)" providerKey="gdal" source="./rasters/google_25d_diff_2016_2023_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="sentinel2_rgb" name="Sentinel-2 Summer True-Colour RGB (10m)" providerKey="gdal" source="./rasters/sentinel2_summer_rgb_3857.tif">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

    <!-- Group 6: Web Basemaps -->
    <layer-tree-group checked="Qt::Checked" expanded="1" name="06_Web_Basemaps">
      <customproperties><Option/></customproperties>
      <layer-tree-layer checked="Qt::Checked" expanded="1" id="google_satellite" name="Google Satellite Hybrid" providerKey="wms" source="type=xyz&amp;url=https://mt1.google.com/vt/lyrs%3Dy%26x%3D{{x}}%26y%3D{{y}}%26z%3D{{z}}&amp;zmax=20&amp;zmin=0">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="osm_standard" name="OpenStreetMap Standard" providerKey="wms" source="type=xyz&amp;url=https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png&amp;zmax=19&amp;zmin=0">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
      <layer-tree-layer checked="Qt::Unchecked" expanded="0" id="carto_dark" name="CartoDB Dark Matter (3D Glow Mode)" providerKey="wms" source="type=xyz&amp;url=https://a.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}.png&amp;zmax=19&amp;zmin=0">
        <customproperties><Option/></customproperties>
      </layer-tree-layer>
    </layer-tree-group>

  </layer-tree-group>

  <mapcanvas annotationsVisible="1" name="theMapCanvas">
    <units>meters</units>
    <extent>
      <xMinimum>338000</xMinimum>
      <yMinimum>4406500</yMinimum>
      <xMaximum>342500</xMaximum>
      <yMaximum>4411500</yMaximum>
    </extent>
    <rotation>0</rotation>
    <destressor id="EPSG:3857"/>
  </mapcanvas>

  <projectlayers>

    <!-- LAYER: alger3d_buildings_height -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_buildings_height" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_buildings_height</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_buildings</datasource>
      <layername>Alger3D Buildings (Height Ensemble - 3D Ready)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 attr="h_ens" type="graduatedSymbol" forceraster="0">
        <ranges>
          <range lower="0.0" upper="6.0" symbol="0" label="0 – 6 m (1-2 storeys)"/>
          <range lower="6.0" upper="12.0" symbol="1" label="6 – 12 m (2-4 storeys)"/>
          <range lower="12.0" upper="18.0" symbol="2" label="12 – 18 m (4-6 storeys)"/>
          <range lower="18.0" upper="25.0" symbol="3" label="18 – 25 m (6-8 storeys)"/>
          <range lower="25.0" upper="60.0" symbol="4" label="25+ m (High-rise)"/>
        </ranges>
        <symbols>
          <symbol name="0" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="68,1,84,242"/>
              <prop k="outline_color" v="25,25,25,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="1" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="59,82,139,242"/>
              <prop k="outline_color" v="25,25,25,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="2" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="33,145,140,242"/>
              <prop k="outline_color" v="25,25,25,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="3" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="94,201,98,242"/>
              <prop k="outline_color" v="25,25,25,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="4" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="253,231,37,242"/>
              <prop k="outline_color" v="25,25,25,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
      <renderer-3d type="vector">
        <vector-layer-3d-renderer>
          <symbol type="polygon">
            <data alt-binding="centroid" alt-clamping="relative" culling-mode="no-culling" extrusion-height="h_ens" height="0" invert-normals="0"/>
            <material ambient="40,40,40,255" diffuse="120,140,160,255" specular="255,255,255,255" shininess="20"/>
            <edge-width>0.5</edge-width>
          </symbol>
        </vector-layer-3d-renderer>
      </renderer-3d>
      <blendMode>0</blendMode>
    </maplayer>

    <!-- LAYER: alger3d_buildings_morpho -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_buildings_morpho" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_buildings_morpho</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_buildings</datasource>
      <layername>Alger3D Buildings (Medina Party Walls)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 attr="shared_wall_ratio" type="graduatedSymbol" forceraster="0">
        <ranges>
          <range lower="0.0" upper="0.05" symbol="0" label="Standalone (0% Shared Walls)"/>
          <range lower="0.05" upper="0.30" symbol="1" label="Low Adjacency (5-30%)"/>
          <range lower="0.30" upper="0.60" symbol="2" label="Moderate Party Walls (30-60%)"/>
          <range lower="0.60" upper="1.00" symbol="3" label="Dense Medina Core (&gt;60% Shared)"/>
        </ranges>
        <symbols>
          <symbol name="0" type="fill" alpha="0.9">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="254,232,200,230"/>
              <prop k="outline_color" v="50,50,50,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="1" type="fill" alpha="0.9">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="253,187,132,230"/>
              <prop k="outline_color" v="50,50,50,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="2" type="fill" alpha="0.9">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="239,101,72,230"/>
              <prop k="outline_color" v="50,50,50,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="3" type="fill" alpha="0.9">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="177,0,38,230"/>
              <prop k="outline_color" v="50,50,50,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: alger3d_buildings_roof -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_buildings_roof" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_buildings_roof</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_buildings</datasource>
      <layername>Alger3D Buildings (Sentinel-2 Roof Tint)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 symbollevels="0" type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="1">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="180,180,180,255"/>
              <prop k="outline_color" v="40,40,40,255"/>
              <prop k="outline_width" v="0.2"/>
              <data_defined_properties>
                <Option type="Map">
                  <Option type="QString" name="name" value=""/>
                  <Option type="Map" name="properties">
                    <Option type="Map" name="fillColor">
                      <Option type="bool" name="active" value="true"/>
                      <Option type="QString" name="expression" value="&quot;roof_hex&quot;"/>
                      <Option type="int" name="type" value="3"/>
                    </Option>
                  </Option>
                  <Option type="QString" name="type" value="collection"/>
                </Option>
              </data_defined_properties>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: alger3d_buildings_change -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_buildings_change" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_buildings_change</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_buildings</datasource>
      <layername>Alger3D Buildings (2016-2023 Height Change)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 attr="flag_growth" type="categorizedSymbol" forceraster="0">
        <categories>
          <category symbol="0" value="0" label="Stable Height (&lt; 3m delta)"/>
          <category symbol="1" value="1" label="Significant Vertical Growth (&gt;= 3m)"/>
        </categories>
        <symbols>
          <symbol name="0" type="fill" alpha="0.8">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="200,200,200,180"/>
              <prop k="outline_color" v="80,80,80,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
          <symbol name="1" type="fill" alpha="0.95">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="227,26,28,245"/>
              <prop k="outline_color" v="140,0,0,255"/>
              <prop k="outline_width" v="0.4"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: osm_streets -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="osm_streets" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Line">
      <id>osm_streets</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=osm_streets</datasource>
      <layername>OpenStreetMap Streets Network</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="line" alpha="0.9">
            <layer pass="0" class="SimpleLine">
              <prop k="line_color" v="255,255,255,220"/>
              <prop k="line_width" v="0.6"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: overture_buildings_raw -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="overture_buildings_raw" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>overture_buildings_raw</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=overture_buildings_raw</datasource>
      <layername>Raw Overture Footprints (4,442)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="0.4">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="100,100,100,80"/>
              <prop k="outline_color" v="0,200,255,255"/>
              <prop k="outline_width" v="0.3"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: osm_buildings -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="osm_buildings" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>osm_buildings</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=osm_buildings</datasource>
      <layername>OpenStreetMap Buildings</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="0.5">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="254,178,76,120"/>
              <prop k="outline_color" v="227,74,51,255"/>
              <prop k="outline_width" v="0.2"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: alger3d_aoi -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_aoi" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_aoi</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_aoi</datasource>
      <layername>Research AOI Boundary (1.89 km2)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="1">
            <layer pass="0" class="SimpleLine">
              <prop k="line_color" v="255,215,0,255"/>
              <prop k="line_width" v="1.2"/>
              <prop k="customdash" v="5;2"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: alger3d_districts -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="alger3d_districts" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>alger3d_districts</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=alger3d_districts</datasource>
      <layername>Research Districts (Casbah, Bab El Oued, Telemly)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 attr="district" type="categorizedSymbol" forceraster="0">
        <categories>
          <category symbol="0" value="casbah" label="Casbah (Historic Medina)"/>
          <category symbol="1" value="bab_el_oued" label="Bab El Oued (Coastal Grid)"/>
          <category symbol="2" value="telemly" label="Telemly (Forested Terraces)"/>
        </categories>
        <symbols>
          <symbol name="0" type="fill" alpha="0.25">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="228,26,28,60"/>
              <prop k="outline_color" v="228,26,28,255"/>
              <prop k="outline_width" v="0.8"/>
            </layer>
          </symbol>
          <symbol name="1" type="fill" alpha="0.25">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="55,126,184,60"/>
              <prop k="outline_color" v="55,126,184,255"/>
              <prop k="outline_width" v="0.8"/>
            </layer>
          </symbol>
          <symbol name="2" type="fill" alpha="0.25">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="77,175,74,60"/>
              <prop k="outline_color" v="77,175,74,255"/>
              <prop k="outline_width" v="0.8"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: official_communes -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="official_communes" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>official_communes</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=official_communes</datasource>
      <layername>Official Communes</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="0.15">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="152,78,163,40"/>
              <prop k="outline_color" v="152,78,163,255"/>
              <prop k="outline_width" v="0.6"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- LAYER: wilaya_16 -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="wilaya_16" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="vector" geometry="Polygon">
      <id>wilaya_16</id>
      <datasource>./ALGER3D_Showcase.gpkg|layername=wilaya_16</datasource>
      <layername>Wilaya 16 (Province 768 km2)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider encoding="UTF-8">ogr</provider>
      <renderer-v2 type="singleSymbol" forceraster="0">
        <symbols>
          <symbol name="0" type="fill" alpha="0.1">
            <layer pass="0" class="SimpleFill">
              <prop k="color" v="0,0,0,0"/>
              <prop k="outline_color" v="50,50,50,200"/>
              <prop k="outline_width" v="0.8"/>
            </layer>
          </symbol>
        </symbols>
      </renderer-v2>
    </maplayer>

    <!-- RASTERS -->
    <!-- LAYER: fabdem_hillshade -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="fabdem_hillshade" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>fabdem_hillshade</id>
      <datasource>./rasters/fabdem_hillshade_3857.tif</datasource>
      <layername>FABDEM Hillshade (Shaded Relief 315°)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" band="1" opacity="0.65" type="singlebandcolordata">
          <rasterTransparency/>
        </rasterrenderer>
      </pipe>
      <blendMode>6</blendMode>
    </maplayer>

    <!-- LAYER: fabdem_dtm -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="fabdem_dtm" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>fabdem_dtm</id>
      <datasource>./rasters/fabdem_dtm_3857.tif</datasource>
      <layername>FABDEM Bare-Earth DTM (30m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" band="1" opacity="0.8" type="singlebandpseudocolor">
          <rastershader>
            <colorrampshader classificationMode="1" clip="0" colorRampType="INTERPOLATED" maximumValue="125" minimumValue="0">
              <item alpha="255" color="#2c7bb6" label="0 m (Sea level)" value="0"/>
              <item alpha="255" color="#abd9e9" label="25 m" value="25"/>
              <item alpha="255" color="#ffffbf" label="50 m" value="50"/>
              <item alpha="255" color="#fdae61" label="80 m" value="80"/>
              <item alpha="255" color="#d7191c" label="120 m (Telemly heights)" value="120"/>
            </colorrampshader>
          </rastershader>
        </rasterrenderer>
      </pipe>
    </maplayer>

    <!-- LAYER: glo30_dsm -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="glo30_dsm" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>glo30_dsm</id>
      <datasource>./rasters/glo30_dsm_3857.tif</datasource>
      <layername>Copernicus GLO-30 DSM (30m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
    </maplayer>

    <!-- LAYER: ndsm_surface -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="ndsm_surface" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>ndsm_surface</id>
      <datasource>./rasters/ndsm_surface_3857.tif</datasource>
      <layername>nDSM Normalized Canopy Height (DSM - DTM)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" band="1" opacity="0.85" type="singlebandpseudocolor">
          <rastershader>
            <colorrampshader classificationMode="1" clip="0" colorRampType="INTERPOLATED" maximumValue="35" minimumValue="0">
              <item alpha="0" color="#ffffff" label="0 m (Ground)" value="0"/>
              <item alpha="255" color="#440154" label="5 m" value="5"/>
              <item alpha="255" color="#3b528b" label="10 m" value="10"/>
              <item alpha="255" color="#21918c" label="15 m" value="15"/>
              <item alpha="255" color="#5ec962" label="20 m" value="20"/>
              <item alpha="255" color="#fde725" label="30+ m (Roofs &amp; Canopy)" value="30"/>
            </colorrampshader>
          </rastershader>
        </rasterrenderer>
      </pipe>
    </maplayer>

    <!-- LAYER: google_25d_2023 -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="google_25d_2023" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>google_25d_2023</id>
      <datasource>./rasters/google_25d_2023_height_3857.tif</datasource>
      <layername>Google Open Buildings 2.5D (2023 Height 1m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" band="1" opacity="0.9" type="singlebandpseudocolor">
          <rastershader>
            <colorrampshader classificationMode="1" clip="0" colorRampType="INTERPOLATED" maximumValue="40" minimumValue="2.5">
              <item alpha="255" color="#30123b" label="2.5 m" value="2.5"/>
              <item alpha="255" color="#4662d8" label="8 m" value="8"/>
              <item alpha="255" color="#1ae4b6" label="14 m" value="14"/>
              <item alpha="255" color="#a2fc3c" label="20 m" value="20"/>
              <item alpha="255" color="#faba39" label="28 m" value="28"/>
              <item alpha="255" color="#7a0403" label="40 m" value="40"/>
            </colorrampshader>
          </rastershader>
        </rasterrenderer>
      </pipe>
    </maplayer>

    <!-- LAYER: google_25d_2016 -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="google_25d_2016" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>google_25d_2016</id>
      <datasource>./rasters/google_25d_2016_height_3857.tif</datasource>
      <layername>Google Open Buildings 2.5D (2016 Height 1m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
    </maplayer>

    <!-- LAYER: google_25d_diff -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="google_25d_diff" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>google_25d_diff</id>
      <datasource>./rasters/google_25d_diff_2016_2023_3857.tif</datasource>
      <layername>Google 2.5D Height Delta (2016-2023 1m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" band="1" opacity="0.9" type="singlebandpseudocolor">
          <rastershader>
            <colorrampshader classificationMode="1" clip="0" colorRampType="INTERPOLATED" maximumValue="15" minimumValue="-15">
              <item alpha="255" color="#0571b0" label="-15 m (Demolition/Decrease)" value="-15"/>
              <item alpha="255" color="#92c5de" label="-3 m" value="-3"/>
              <item alpha="0" color="#f7f7f7" label="0 m (Stable)" value="0"/>
              <item alpha="255" color="#f4a582" label="+3 m" value="3"/>
              <item alpha="255" color="#ca0020" label="+15 m (Vertical Construction)" value="15"/>
            </colorrampshader>
          </rastershader>
        </rasterrenderer>
      </pipe>
    </maplayer>

    <!-- LAYER: sentinel2_rgb -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="sentinel2_rgb" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>sentinel2_rgb</id>
      <datasource>./rasters/sentinel2_summer_rgb_3857.tif</datasource>
      <layername>Sentinel-2 Summer True-Colour RGB (10m)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>gdal</provider>
      <pipe>
        <rasterrenderer alphaBand="-1" blueBand="3" greenBand="2" opacity="1" redBand="1" type="multibandcolor">
          <rasterTransparency/>
        </rasterrenderer>
      </pipe>
    </maplayer>

    <!-- BASEMAPS -->
    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="google_satellite" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>google_satellite</id>
      <datasource>type=xyz&amp;url=https://mt1.google.com/vt/lyrs%3Dy%26x%3D{{x}}%26y%3D{{y}}%26z%3D{{z}}&amp;zmax=20&amp;zmin=0</datasource>
      <layername>Google Satellite Hybrid</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>wms</provider>
      <pipe><rasterrenderer alphaBand="-1" band="1" opacity="1" type="singlebandcolordata"/></pipe>
    </maplayer>

    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="osm_standard" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>osm_standard</id>
      <datasource>type=xyz&amp;url=https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png&amp;zmax=19&amp;zmin=0</datasource>
      <layername>OpenStreetMap Standard</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>wms</provider>
      <pipe><rasterrenderer alphaBand="-1" band="1" opacity="1" type="singlebandcolordata"/></pipe>
    </maplayer>

    <maplayer autoRefreshTime="0" hasScaleBasedVisibilityFlag="0" id="carto_dark" maxScale="0" minScale="1e+08" refreshOnNotifyEnabled="0" styleCategories="AllStyleCategories" type="raster">
      <id>carto_dark</id>
      <datasource>type=xyz&amp;url=https://a.basemaps.cartocdn.com/dark_all/{{z}}/{{x}}/{{y}}.png&amp;zmax=19&amp;zmin=0</datasource>
      <layername>CartoDB Dark Matter (3D Glow Mode)</layername>
      <srs>
{SRS_3857_XML}
      </srs>
      <provider>wms</provider>
      <pipe><rasterrenderer alphaBand="-1" band="1" opacity="1" type="singlebandcolordata"/></pipe>
    </maplayer>

  </projectlayers>

</qgis>
"""
    QGS_PATH.write_text(qgs_content, encoding="utf-8")
    print(f"   [OK] Generated {QGS_PATH.name} in EPSG:3857")


def main():
    print("=================================================================")
    print("  BUILDING 100% ALGIERS-ALIGNED QGIS MASTER SHOWCASE (EPSG:3857)")
    print("=================================================================")
    export_rasters()
    export_vectors()
    generate_qgis_project()
    print("=================================================================")
    print(f"  SHOWCASE READY: {QGS_PATH}")
    print(f"  GEOPACKAGE:     {GPKG_PATH}")
    print("=================================================================")


if __name__ == "__main__":
    main()
