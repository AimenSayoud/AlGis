"""Hermetic tests for the GeoLibre project exporter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_geolibre_project_file_validity():
    """Verify the generated .geolibre.json has valid structure, layers, camera and 3D extrusion."""
    project_path = REPO_ROOT / "gis" / "alger3d.geolibre.json"
    if not project_path.exists():
        pytest.skip("alger3d.geolibre.json not generated yet")

    data = json.loads(project_path.read_text(encoding="utf-8"))
    assert "mapView" in data
    map_view = data["mapView"]
    assert map_view.get("pitch") == 50.0
    assert map_view.get("bearing") == -25.0
    assert len(map_view.get("center", [])) == 2

    assert "layers" in data
    assert len(data["layers"]) >= 4

    layer_names = [lyr["name"] for lyr in data["layers"]]
    assert "AOI Boundary" in layer_names
    assert "Districts" in layer_names
    assert "OSM Roads & Medina Steps" in layer_names
    assert "ALGER-3D Buildings" in layer_names

    # Check 3D extrusion settings on buildings
    bld_layer = next(lyr for lyr in data["layers"] if lyr["name"] == "ALGER-3D Buildings")
    bld_style = bld_layer.get("style", {})
    assert bld_style.get("extrusionEnabled") is True
    assert bld_style.get("extrusionHeightProperty") == "render_h"
    assert bld_style.get("extrusionHeightScale") == 1.0
    assert bld_style.get("extrusionColor") == "#c4b5a0"
    assert bld_style.get("fillColor") == "#c4b5a0"
    assert bld_style.get("extrusionOpacity") == 0.95

    # Check camelCase style formatting on vector layers
    aoi_layer = next(lyr for lyr in data["layers"] if lyr["name"] == "AOI Boundary")
    aoi_style = aoi_layer.get("style", {})
    assert aoi_style.get("strokeColor") == "#38bdf8"
    assert aoi_style.get("strokeWidth") == 2
    assert aoi_style.get("fillOpacity") == 0.0

    roads_layer = next(lyr for lyr in data["layers"] if lyr["name"] == "OSM Roads & Medina Steps")
    roads_style = roads_layer.get("style", {})
    assert roads_style.get("strokeColor") == "#f59e0b"
    assert roads_style.get("strokeWidth") == 1.8


def test_geolibre_html_viewer_contains_iframe_and_project():
    """Verify the standalone HTML viewer embeds the GeoLibre project, permissions, and fallback."""
    html_path = REPO_ROOT / "gis" / "alger3d_geolibre.html"
    if not html_path.exists():
        pytest.skip("alger3d_geolibre.html not generated yet")

    content = html_path.read_text(encoding="utf-8")
    assert "<iframe" in content
    assert "web.geolibre.app" in content
    assert "geolibre-project" in content
    assert "ALGER-3D Buildings" in content

    # Verify enhanced iframe permissions
    assert "cross-origin-isolated" in content
    assert "webgl" in content

    # Verify local file protocol assistance
    assert "file-protocol-banner" in content
    assert "alger3d_interactive_3d.html" in content
