"""Hermetic tests for the GeoLibre project exporter."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_geolibre_project_file_validity():
    """Verify the generated .geolibre.json has valid structure, layers, and 3D extrusion."""
    project_path = REPO_ROOT / "gis" / "alger3d.geolibre.json"
    if not project_path.exists():
        pytest.skip("alger3d.geolibre.json not generated yet")

    data = json.loads(project_path.read_text(encoding="utf-8"))
    assert "mapView" in data
    assert "layers" in data
    assert len(data["layers"]) >= 3

    layer_names = [lyr["name"] for lyr in data["layers"]]
    assert "AOI Boundary" in layer_names
    assert "Districts" in layer_names
    assert "ALGER-3D Buildings" in layer_names

    bld_layer = next(lyr for lyr in data["layers"] if lyr["name"] == "ALGER-3D Buildings")
    style = bld_layer.get("style", {})
    assert style.get("extrusionEnabled") is True
    assert style.get("extrusionHeightProperty") == "render_h"


def test_geolibre_html_viewer_contains_iframe_and_project():
    """Verify the standalone HTML viewer embeds the GeoLibre project and web app."""
    html_path = REPO_ROOT / "gis" / "alger3d_geolibre.html"
    if not html_path.exists():
        pytest.skip("alger3d_geolibre.html not generated yet")

    content = html_path.read_text(encoding="utf-8")
    assert "<iframe" in content
    assert "web.geolibre.app" in content
    assert "geolibre-project" in content
    assert "ALGER-3D Buildings" in content
