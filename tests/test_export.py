"""Exports, and the licence gate that makes leakage structurally impossible."""

from __future__ import annotations

import json

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from alger3d.export import (
    ExportError,
    check_variant,
    to_cityjson,
    variant_path,
    web_attributes,
)


@pytest.fixture
def buildings():
    return gpd.GeoDataFrame(
        {
            "bid": ["a", "b"],
            "district": ["casbah", "telemly"],
            "z_base": [100.0, 110.0],
            "z_roof": [115.0, 128.0],
            "h_ens": [15.0, 18.0],
            "h_sd": [1.2, 0.8],
            "n_src": [3, 2],
            "render_h": [14.0, 17.0],
        },
        geometry=[box(0, 0, 10, 10), box(20, 0, 30, 12)],
        crs="EPSG:32631",
    )


def test_open_variant_refuses_a_table_carrying_fabdem_derived_columns(buildings, cfg):
    """Risk R4: the operator cannot forget, because the export refuses."""
    with pytest.raises(ExportError, match="z_base \\(noncommercial\\)"):
        check_variant(buildings, cfg, "open")


def test_open_variant_accepts_a_table_with_only_open_columns(buildings, cfg):
    open_only = buildings.drop(columns=["z_base", "z_roof"])
    assert check_variant(open_only, cfg, "open") == []


def test_open_variant_refuses_vhr_derived_heights(buildings, cfg):
    buildings["h_vhr"] = [16.0, 19.0]
    with pytest.raises(ExportError, match="h_vhr \\(restricted\\)"):
        check_variant(buildings.drop(columns=["z_base", "z_roof"]), cfg, "open")


def test_research_variant_accepts_everything(buildings, cfg):
    buildings["h_vhr"] = [16.0, 19.0]
    assert set(check_variant(buildings, cfg, "research")) >= {"z_base", "z_roof", "h_vhr"}


def test_variant_path_carries_the_suffix(cfg):
    assert variant_path(cfg, "outputs", "buildings", ".geojson", "open").name == (
        "buildings_open.geojson"
    )


def test_web_attributes_keep_only_what_the_viewer_needs(buildings):
    columns = list(web_attributes(buildings).columns)
    assert "render_h" in columns
    assert "z_base" not in columns
    assert columns[-1] == "geometry"


def test_web_export_without_render_height_is_refused(buildings):
    with pytest.raises(ExportError, match="render_h is missing"):
        web_attributes(buildings.drop(columns=["render_h"]))


def test_cityjson_carries_absolute_elevations(buildings, cfg, tmp_path):
    path = to_cityjson(buildings, tmp_path / "m.city.json", cfg, attributes=("h_ens", "district"))
    doc = json.loads(path.read_text())

    assert doc["type"] == "CityJSON"
    assert set(doc["CityObjects"]) == {"a", "b"}
    scale = doc["transform"]["scale"][2]
    z_values = sorted({round(v[2] * scale, 3) for v in doc["vertices"]})
    assert 100.0 in z_values and 115.0 in z_values  # absolute, not relative


def test_cityjson_has_ground_wall_and_roof_semantics(buildings, cfg, tmp_path):
    path = to_cityjson(buildings, tmp_path / "m.city.json", cfg)
    doc = json.loads(path.read_text())
    semantics = doc["CityObjects"]["a"]["geometry"][0]["semantics"]
    assert [s["type"] for s in semantics["surfaces"]] == [
        "GroundSurface",
        "RoofSurface",
        "WallSurface",
    ]
    # A square prism: one ground, four walls, one roof.
    assert semantics["values"][0] == [0, 2, 2, 2, 2, 1]


def test_cityjson_carries_attributes(buildings, cfg, tmp_path):
    path = to_cityjson(buildings, tmp_path / "m.city.json", cfg, attributes=("h_ens", "district"))
    doc = json.loads(path.read_text())
    assert doc["CityObjects"]["a"]["attributes"]["district"] == "casbah"
    assert doc["CityObjects"]["a"]["attributes"]["h_ens"] == 15.0


def test_cityjson_refuses_a_roof_below_its_base(buildings, cfg, tmp_path):
    buildings.loc[0, "z_roof"] = 90.0
    with pytest.raises(ExportError, match="roof below their base"):
        to_cityjson(buildings, tmp_path / "m.city.json", cfg)


def test_cityjson_refuses_a_non_metric_crs(buildings, cfg, tmp_path):
    with pytest.raises(Exception, match="EPSG:32631"):
        to_cityjson(buildings.to_crs("EPSG:4326"), tmp_path / "m.city.json", cfg)


def test_cityjson_skips_buildings_without_elevations(buildings, cfg, tmp_path):
    buildings.loc[1, "z_roof"] = np.nan
    doc = json.loads(to_cityjson(buildings, tmp_path / "m.city.json", cfg).read_text())
    assert set(doc["CityObjects"]) == {"a"}


def test_cityjson_needs_its_elevation_columns(buildings, cfg, tmp_path):
    with pytest.raises(ExportError, match="needs a 'z_base' column"):
        to_cityjson(buildings.drop(columns=["z_base"]), tmp_path / "m.city.json", cfg)


def test_cityjson_preserves_interior_rings_and_courtyard_walls(cfg, tmp_path):
    from shapely.geometry import Polygon

    # Box [0, 10] x [0, 10] with courtyard hole [3, 7] x [3, 7]
    poly_with_hole = Polygon(
        [(0, 0), (10, 0), (10, 10), (0, 10)], [[(3, 3), (7, 3), (7, 7), (3, 7)]]
    )
    gdf = gpd.GeoDataFrame(
        {
            "bid": ["courtyard_house"],
            "district": ["casbah"],
            "z_base": [50.0],
            "z_roof": [65.0],
            "h_ens": [15.0],
        },
        geometry=[poly_with_hole],
        crs="EPSG:32631",
    )
    path = to_cityjson(gdf, tmp_path / "courtyard.city.json", cfg)
    doc = json.loads(path.read_text())
    obj = doc["CityObjects"]["courtyard_house"]
    boundaries = obj["geometry"][0]["boundaries"][0]
    semantics = obj["geometry"][0]["semantics"]

    # Ground face should have 2 rings (exterior + interior ring)
    ground_face = boundaries[0]
    assert len(ground_face) == 2, "Ground face must carry exterior and interior hole rings"

    # Roof face should have 2 rings (exterior + interior ring)
    roof_face = boundaries[-1]
    assert len(roof_face) == 2, "Roof face must carry exterior and interior hole rings"

    # Walls should include 4 exterior walls + 4 courtyard walls = 8 walls
    wall_faces = boundaries[1:-1]
    assert len(wall_faces) == 8, "Must generate 4 exterior walls and 4 courtyard walls"

    # Total 10 faces (1 ground, 8 walls, 1 roof)
    assert len(boundaries) == 10
    assert semantics["values"][0] == [0, 2, 2, 2, 2, 2, 2, 2, 2, 1]
