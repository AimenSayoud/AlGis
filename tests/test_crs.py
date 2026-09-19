"""Datum handling.

The EGM2008 grid may not be installed in every environment. That is precisely the case
these tests are about: the conversion must **raise**, never return an unconverted
number. Over Algiers the separation is around 40 m, so a silent pass-through would turn
a 15 m building into a 55 m one.
"""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import box

from alger3d.crs import (
    CRSError,
    GeoidGridMissingError,
    assert_crs,
    egm08_to_ell,
    ell_to_egm08,
    geoid_grid_available,
    is_ellipsoidal_column,
    to_crs,
)

ALGIERS_LON, ALGIERS_LAT = 3.06, 36.78
grid_required = pytest.mark.skipif(
    not geoid_grid_available(),
    reason="PROJ has no EGM2008 grid; install proj-data or enable pyproj network access",
)


def test_ellipsoidal_columns_are_recognised_by_their_suffix():
    assert is_ellipsoidal_column("h_ph_ell")
    assert not is_ellipsoidal_column("z_roof")


def test_conversion_raises_rather_than_returning_the_input_unchanged():
    """The whole point: no grid means no number, not a wrong number."""
    if geoid_grid_available():
        pytest.skip("grid is installed; the failure path cannot be exercised")
    with pytest.raises(GeoidGridMissingError, match="EGM2008"):
        ell_to_egm08(np.array([ALGIERS_LON]), np.array([ALGIERS_LAT]), np.array([100.0]))


@grid_required
def test_geoid_separation_over_algiers_is_about_forty_metres():
    z_egm = ell_to_egm08(np.array([ALGIERS_LON]), np.array([ALGIERS_LAT]), np.array([100.0]))
    assert 30.0 < 100.0 - float(z_egm[0]) < 55.0


@grid_required
def test_conversion_round_trips():
    z = np.array([100.0, 250.0])
    lon = np.full(2, ALGIERS_LON)
    lat = np.full(2, ALGIERS_LAT)
    back = egm08_to_ell(lon, lat, ell_to_egm08(lon, lat, z))
    assert back == pytest.approx(z, abs=1e-6)


def test_mismatched_array_shapes_are_rejected_before_any_transformation():
    with pytest.raises(ValueError, match="share a shape"):
        ell_to_egm08(np.array([1.0, 2.0]), np.array([1.0]), np.array([1.0]))


def test_assert_crs_accepts_matching_vectors():
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[box(0, 0, 1, 1)], crs="EPSG:32631")
    assert_crs(gdf, "EPSG:32631")


def test_assert_crs_rejects_a_different_crs():
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[box(0, 0, 1, 1)], crs="EPSG:4326")
    with pytest.raises(CRSError, match="expected EPSG:32631"):
        assert_crs(gdf, "EPSG:32631", "footprints")


def test_assert_crs_rejects_data_with_no_crs():
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[box(0, 0, 1, 1)])
    with pytest.raises(CRSError, match="declares no CRS"):
        assert_crs(gdf, "EPSG:32631")


def test_assert_crs_reads_the_rio_accessor_on_rasters(sloping_dtm):
    assert_crs(sloping_dtm, "EPSG:32631", "dtm")


def test_to_crs_refuses_to_guess_a_missing_crs():
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[box(0, 0, 1, 1)])
    with pytest.raises(CRSError, match="refusing to guess"):
        to_crs(gdf, "EPSG:32631")


def test_to_crs_reprojects_when_the_crs_is_declared():
    gdf = gpd.GeoDataFrame({"a": [1]}, geometry=[box(3.0, 36.7, 3.1, 36.8)], crs="EPSG:4326")
    assert to_crs(gdf, "EPSG:32631").crs.to_epsg() == 32631
