"""Terrain attributes on a known slope.

Every expected value is derived from the fixture's definition (``z = 100 + 0.25x``),
not recorded from a previous run, so these tests fail if the maths changes rather than
merely if the output changes.
"""

from __future__ import annotations

import numpy as np
import pytest

from alger3d.terrain import base_attributes, basement_exceeded, boundary_z, slope_aspect


def test_boundary_sampling_covers_the_full_terrain_drop(sloping_dtm, square_building):
    """A 20 m footprint on a 25 % slope spans exactly 5 m of ground."""
    z = boundary_z(square_building.geometry.iloc[0], sloping_dtm, step_m=1.0)
    assert z.size > 0
    assert z.min() == pytest.approx(110.0, abs=0.2)  # downhill edge at x=40
    assert z.max() == pytest.approx(115.0, abs=0.2)  # uphill edge at x=60


def test_densification_is_what_finds_the_drop(sloping_dtm, square_building):
    """Sampling only the four corners would still find it; a long façade would not.

    A 40 m wide, 2 m deep footprint has only two vertices along its downhill façade, so
    without densification the interior of that façade is never sampled.
    """
    import geopandas as gpd
    from shapely.geometry import box

    wide = gpd.GeoDataFrame({"bid": ["w"]}, geometry=[box(20, 50, 60, 52)], crs="EPSG:32631")
    dense = boundary_z(wide.geometry.iloc[0], sloping_dtm, step_m=1.0)
    assert dense.size > 20
    assert dense.max() - dense.min() == pytest.approx(10.0, abs=0.3)


def test_z_base_is_the_downhill_facade(sloping_dtm, square_building):
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    assert attrs.z_base[0] == pytest.approx(110.0, abs=0.2)


def test_z_ground_centroid_is_terrain_under_the_centroid(sloping_dtm, square_building):
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    assert attrs.z_ground_centroid[0] == pytest.approx(112.5, abs=0.2)


def test_ground_range_equals_the_drop_across_the_footprint(sloping_dtm, square_building):
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.0)
    assert attrs.ground_range[0] == pytest.approx(5.0, abs=0.3)


def test_base_is_never_above_the_centroid_ground(sloping_dtm, square_building):
    attrs = base_attributes(square_building, sloping_dtm, step_m=1.0, q=0.05)
    assert attrs.z_base[0] <= attrs.z_ground_centroid[0]


def test_quantile_resists_a_single_spurious_low_sample(sloping_dtm, square_building):
    """q=0.05 must not chase one bad pixel the way min() would."""
    poked = sloping_dtm.copy()
    # A three-pixel hole on the western (downhill) edge, which boundary_z does sample:
    # roughly 2 % of the ring, well under the 5 % quantile.
    poked[95:98, 79:81] = 50.0
    attrs = base_attributes(square_building, poked, step_m=0.5, q=0.05)
    assert attrs.z_min[0] < 105.0  # the minimum chased the hole
    assert attrs.z_base[0] > 105.0  # the quantile did not


def test_footprint_off_the_raster_yields_nan(sloping_dtm):
    import geopandas as gpd
    from shapely.geometry import box

    far = gpd.GeoDataFrame({"bid": ["x"]}, geometry=[box(500, 500, 510, 510)], crs="EPSG:32631")
    attrs = base_attributes(far, sloping_dtm)
    assert np.isnan(attrs.z_base[0])


def test_slope_matches_the_analytic_gradient(sloping_dtm):
    slope, _ = slope_aspect(sloping_dtm)
    expected = np.degrees(np.arctan(0.25))
    assert np.nanmedian(slope.values) == pytest.approx(expected, abs=1e-6)


def test_aspect_points_downslope(sloping_dtm):
    """Terrain rising eastward means the downslope direction is west, i.e. 270°."""
    _, aspect = slope_aspect(sloping_dtm)
    assert np.nanmedian(aspect.values) == pytest.approx(270.0, abs=1e-6)


def test_basement_flag_is_false_when_the_drop_fits():
    assert not basement_exceeded(np.array([112.5]), np.array([110.0]), 10.0)[0]


def test_basement_flag_is_true_when_the_drop_exceeds_ten_metres():
    assert basement_exceeded(np.array([120.0]), np.array([105.0]), 10.0)[0]


def test_basement_flag_is_false_for_nan_rather_than_raising():
    assert not basement_exceeded(np.array([np.nan]), np.array([100.0]), 10.0)[0]
