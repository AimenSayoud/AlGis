"""Export ALGER-3D to an open-source, cloud-native GeoLibre project and HTML viewer."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
from geolibre import Map

REPO_ROOT = Path(__file__).resolve().parent.parent


def build_geolibre_project(
    output_json: Path | None = None,
    output_html: Path | None = None,
) -> tuple[Path, Path]:
    """Generate the GeoLibre project JSON and standalone HTML app for ALGER-3D."""
    json_path = output_json or REPO_ROOT / "gis" / "alger3d.geolibre.json"
    html_path = output_html or REPO_ROOT / "gis" / "alger3d_geolibre.html"

    # Algiers transect center (Bab El Oued -> Casbah -> Telemly)
    # Pitch and bearing provide a 3D isometric perspective on the slope
    m = Map(
        center=[3.0557, 36.7832],
        zoom=15.5,
        pitch=50,
        bearing=-25,
        basemap="dark",
    )

    # 1. AOI Boundary
    aoi_file = REPO_ROOT / "gis" / "aoi.geojson"
    if aoi_file.exists():
        m.add_geojson(
            str(aoi_file),
            name="AOI Boundary",
            line_color="#38bdf8",
            line_width=2,
            fill_opacity=0.0,
        )

    # 2. Districts (Bab El Oued, Casbah, Telemly)
    dist_file = REPO_ROOT / "gis" / "districts.geojson"
    if dist_file.exists():
        m.add_geojson(
            str(dist_file),
            name="Districts",
            line_color="#94a3b8",
            line_width=1.5,
            fill_opacity=0.08,
        )

    # 3. OSM Road Network & Medina Steps (from V-006)
    gpkg_path = REPO_ROOT / "gis" / "ALGER3D_Showcase.gpkg"
    if gpkg_path.exists():
        streets = gpd.read_file(gpkg_path, layer="osm_streets").to_crs("EPSG:4326")
        m.add_gdf(
            streets,
            name="OSM Roads & Medina Steps",
            line_color="#f59e0b",
            line_width=1.8,
        )

    # 4. ALGER-3D Buildings with 3D Extrusion
    bld_file = REPO_ROOT / "data" / "03_outputs" / "web" / "buildings.geojson"
    if bld_file.exists():
        m.add_geojson(
            str(bld_file),
            name="ALGER-3D Buildings",
            fill_color="#c4b5a0",
            line_color="#78716c",
            fill_opacity=0.9,
        )

    # Save initial project dictionary
    proj_dict = m.to_project()

    # Enable native 3D extrusion on the building layer
    for layer in proj_dict.get("layers", []):
        if layer.get("name") == "ALGER-3D Buildings":
            layer["style"]["extrusionEnabled"] = True
            layer["style"]["extrusionHeightProperty"] = "render_h"
            layer["style"]["extrusionHeightScale"] = 1.0
            layer["style"]["extrusionColor"] = "#c4b5a0"
            layer["style"]["extrusionOpacity"] = 0.95

    # Write .geolibre.json
    json_path.write_text(json.dumps(proj_dict, indent=2), encoding="utf-8")

    # Load back updated project and export HTML
    m_final = Map()
    m_final.load_project(str(json_path))
    m_final.to_html(str(html_path), title="ALGER-3D — GeoLibre Cloud-Native GIS")

    print(f"-> {json_path.relative_to(REPO_ROOT)} ({json_path.stat().st_size / 1024:.0f} KB)")
    print(f"-> {html_path.relative_to(REPO_ROOT)} ({html_path.stat().st_size / 1024:.0f} KB)")
    return json_path, html_path


if __name__ == "__main__":
    build_geolibre_project()
