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
        basemap="dark",
    )
    # Explicitly set pitch and bearing so camera orientation is written to mapView
    m.set_pitch(50)
    m.set_bearing(-25)

    # 1. AOI Boundary
    aoi_file = REPO_ROOT / "gis" / "aoi.geojson"
    if aoi_file.exists():
        m.add_geojson(
            str(aoi_file),
            name="AOI Boundary",
            strokeColor="#38bdf8",
            strokeWidth=2,
            fillColor="#38bdf8",
            fillOpacity=0.0,
        )

    # 2. Districts (Bab El Oued, Casbah, Telemly)
    dist_file = REPO_ROOT / "gis" / "districts.geojson"
    if dist_file.exists():
        m.add_geojson(
            str(dist_file),
            name="Districts",
            strokeColor="#94a3b8",
            strokeWidth=1.5,
            fillColor="#94a3b8",
            fillOpacity=0.08,
        )

    # 3. OSM Road Network & Medina Steps (from V-006)
    gpkg_path = REPO_ROOT / "gis" / "ALGER3D_Showcase.gpkg"
    if gpkg_path.exists():
        streets = gpd.read_file(gpkg_path, layer="osm_streets").to_crs("EPSG:4326")
        m.add_gdf(
            streets,
            name="OSM Roads & Medina Steps",
            strokeColor="#f59e0b",
            strokeWidth=1.8,
            fillColor="#f59e0b",
            fillOpacity=1.0,
        )

    # 4. ALGER-3D Buildings with 3D Extrusion
    bld_file = REPO_ROOT / "data" / "03_outputs" / "web" / "buildings.geojson"
    if bld_file.exists():
        m.add_geojson(
            str(bld_file),
            name="ALGER-3D Buildings",
            fillColor="#c4b5a0",
            strokeColor="#78716c",
            strokeWidth=1,
            fillOpacity=0.95,
        )

    # Save initial project dictionary
    proj_dict = m.to_project()

    # Ensure native 3D extrusion on the building layer with valid schema
    for layer in proj_dict.get("layers", []):
        if layer.get("name") == "ALGER-3D Buildings":
            layer["style"]["extrusionEnabled"] = True
            layer["style"]["extrusionHeightProperty"] = "render_h"
            layer["style"]["extrusionHeightScale"] = 1.0
            layer["style"]["extrusionColor"] = "#c4b5a0"
            layer["style"]["extrusionOpacity"] = 0.95
            layer["style"]["extrusionBase"] = 0
            layer["style"]["fillColor"] = "#c4b5a0"
            layer["style"]["strokeColor"] = "#78716c"
            layer["style"]["strokeWidth"] = 1
            layer["style"]["fillOpacity"] = 0.95

    # Write .geolibre.json
    json_path.write_text(json.dumps(proj_dict, indent=2), encoding="utf-8")

    # Load back updated project and export HTML with full viewport height
    m_final = Map()
    m_final.load_project(str(json_path))
    m_final.to_html(str(html_path), title="ALGER-3D — GeoLibre Cloud-Native GIS", height="100vh")

    # Post-process the generated HTML:
    # 1. Expand iframe permissions (WebGL, cross-origin-isolated, accelerometer, etc.)
    # 2. Add local file:// security notice with launcher link to standalone 3D viewer
    html_content = html_path.read_text(encoding="utf-8")

    # Upgrade iframe permissions
    html_content = html_content.replace(
        'allow="fullscreen" allowfullscreen',
        'allow="fullscreen; cross-origin-isolated; webgl; accelerometer; gyroscope; clipboard-write" allowfullscreen',
    )

    # Add file:// protocol warning and switch banner
    banner_html = """  <div id="file-protocol-banner" style="display: none; background: #0f172a; color: #f8fafc; border-bottom: 2px solid #38bdf8; padding: 10px 18px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; font-size: 13px; line-height: 1.5; justify-content: space-between; align-items: center; z-index: 9999;">
    <div>
      <strong style="color: #38bdf8;">Browser Notice:</strong> When opened directly via <code>file://</code>, browser security sandbox restrictions can prevent WebGL context allocation in cross-origin iframes.
      For full 3D GeoLibre rendering, serve via HTTP (<code>python3 -m http.server 8080</code> &rarr; <a href="http://localhost:8080/gis/alger3d_geolibre.html" style="color: #38bdf8;">localhost:8080</a>) or launch the standalone viewer:
    </div>
    <div style="display: flex; gap: 8px; margin-left: 16px; flex-shrink: 0;">
      <a href="alger3d_interactive_3d.html" style="background: #0284c7; color: #ffffff; padding: 5px 12px; border-radius: 4px; text-decoration: none; font-weight: 600;">Launch Standalone 3D</a>
      <button onclick="document.getElementById('file-protocol-banner').style.display='none'" style="background: transparent; border: 1px solid #475569; color: #94a3b8; padding: 4px 8px; border-radius: 4px; cursor: pointer;">Dismiss</button>
    </div>
  </div>
  <script>
    if (window.location.protocol === 'file:') {
      var banner = document.getElementById('file-protocol-banner');
      if (banner) banner.style.display = 'flex';
    }
  </script>
"""
    if "<body>" in html_content and 'id="file-protocol-banner"' not in html_content:
        html_content = html_content.replace("<body>", f"<body>\n{banner_html}", 1)

    html_path.write_text(html_content, encoding="utf-8")

    print(f"-> {json_path.relative_to(REPO_ROOT)} ({json_path.stat().st_size / 1024:.0f} KB)")
    print(f"-> {html_path.relative_to(REPO_ROOT)} ({html_path.stat().st_size / 1024:.0f} KB)")
    return json_path, html_path


if __name__ == "__main__":
    build_geolibre_project()
