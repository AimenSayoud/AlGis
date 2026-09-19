"""AOI loading, validation and district assignment, on a synthetic study area."""

from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import Polygon, box

from alger3d.aoi import (
    AOIError,
    aoi_area_km2,
    aoi_buffered,
    assign_districts,
    bbox_wgs84,
    load_aoi,
    load_districts,
    validate_aoi,
)

# A 1.5 km² rectangle near Algiers, split into three strata.
_AOI = box(500_000, 4_070_000, 501_500, 4_071_000)
_STRATA = {
    "bab_el_oued": box(500_000, 4_070_000, 500_500, 4_071_000),
    "casbah": box(500_500, 4_070_000, 501_000, 4_071_000),
    "telemly": box(501_000, 4_070_000, 501_500, 4_071_000),
}


@pytest.fixture
def study_area(tmp_cfg):
    """Write a synthetic AOI and district file into a temporary project."""
    aoi_dir = tmp_cfg.path("raw", "aoi")
    gpd.GeoDataFrame({"name": ["aoi"]}, geometry=[_AOI], crs="EPSG:32631").to_crs(
        "EPSG:4326"
    ).to_file(aoi_dir / "aoi.geojson", driver="GeoJSON")
    gpd.GeoDataFrame(
        {"district": list(_STRATA)}, geometry=list(_STRATA.values()), crs="EPSG:32631"
    ).to_crs("EPSG:4326").to_file(aoi_dir / "districts.geojson", driver="GeoJSON")
    return tmp_cfg


def test_missing_aoi_explains_how_to_create_it(tmp_cfg):
    with pytest.raises(AOIError, match="Draw it in P0"):
        load_aoi(tmp_cfg)


def test_aoi_loads_in_the_metric_working_crs(study_area):
    assert load_aoi(study_area).crs.to_epsg() == 32631


def test_area_is_measured_in_the_metric_crs(study_area):
    assert aoi_area_km2(study_area) == pytest.approx(1.5, abs=0.01)


def test_buffer_grows_the_area(study_area):
    buffered = aoi_buffered(study_area)
    assert buffered.area.sum() > load_aoi(study_area).area.sum()


def test_bbox_is_in_degrees_near_algiers(study_area):
    west, south, east, north = bbox_wgs84(study_area)
    assert 2.5 < west < east < 3.5
    assert 36.0 < south < north < 37.5


def test_validation_passes_for_a_well_formed_study_area(study_area):
    result = validate_aoi(study_area)
    assert result["n_parts"] == 1
    assert result["district_symdiff_share"] < 0.001


def test_validation_rejects_an_area_outside_the_planned_size(study_area):
    """The AOI is frozen at 1-2.5 km²; a fat-fingered polygon must not pass."""
    huge = box(500_000, 4_070_000, 510_000, 4_080_000)
    gpd.GeoDataFrame({"name": ["aoi"]}, geometry=[huge], crs="EPSG:32631").to_file(
        study_area.path("raw", "aoi") / "aoi.geojson", driver="GeoJSON"
    )
    with pytest.raises(AOIError, match="outside the planned range"):
        validate_aoi(study_area)


def test_validation_rejects_districts_that_do_not_tile_the_aoi(study_area):
    """Every building must belong to exactly one stratum."""
    gpd.GeoDataFrame(
        {"district": ["casbah"]},
        geometry=[_STRATA["casbah"]],
        crs="EPSG:32631",
    ).to_file(study_area.path("raw", "aoi") / "districts.geojson", driver="GeoJSON")
    with pytest.raises(AOIError, match="differ from the AOI"):
        validate_aoi(study_area)


def test_validation_rejects_a_multi_feature_aoi(study_area):
    gpd.GeoDataFrame(
        {"name": ["a", "b"]},
        geometry=[
            box(500_000, 4_070_000, 500_500, 4_070_500),
            box(501_000, 4_070_000, 501_500, 4_070_500),
        ],
        crs="EPSG:32631",
    ).to_file(study_area.path("raw", "aoi") / "aoi.geojson", driver="GeoJSON")
    with pytest.raises(AOIError, match="single feature"):
        validate_aoi(study_area)


def test_districts_need_the_configured_column(study_area):
    gpd.GeoDataFrame(
        {"quartier": list(_STRATA)}, geometry=list(_STRATA.values()), crs="EPSG:32631"
    ).to_file(study_area.path("raw", "aoi") / "districts.geojson", driver="GeoJSON")
    with pytest.raises(AOIError, match="no 'district' column"):
        load_districts(study_area)


def test_district_assignment_uses_a_representative_point_not_a_centroid():
    """A concave Casbah block's centroid can fall outside the polygon."""
    # A C-shaped block whose centroid lies in the notch, inside the neighbouring stratum.
    c_shape = Polygon([(0, 0), (30, 0), (30, 10), (12, 10), (12, 20), (30, 20), (30, 30), (0, 30)])
    buildings = gpd.GeoDataFrame({"bid": ["c"]}, geometry=[c_shape], crs="EPSG:32631")
    districts = gpd.GeoDataFrame(
        {"district": ["casbah", "telemly"]},
        geometry=[box(-5, -5, 12, 35), box(12, -5, 35, 35)],
        crs="EPSG:32631",
    )
    # The centroid sits in the notch: outside the building, inside the wrong stratum.
    assert not c_shape.contains(c_shape.centroid)
    assert c_shape.centroid.x > 12
    assert c_shape.representative_point().x < 12
    assert assign_districts(buildings, districts)["district"].iloc[0] == "casbah"


def test_features_outside_every_district_get_a_null_label():
    buildings = gpd.GeoDataFrame(
        {"bid": ["x"]}, geometry=[box(100, 100, 110, 110)], crs="EPSG:32631"
    )
    districts = gpd.GeoDataFrame(
        {"district": ["casbah"]}, geometry=[box(0, 0, 10, 10)], crs="EPSG:32631"
    )
    assert assign_districts(buildings, districts)["district"].isna().all()
