"""Raster helpers, including the refusal to invent terrain detail."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
import pytest
import rioxarray  # noqa: F401 - registers the .rio accessor
import xarray as xr
from shapely.geometry import box

from alger3d.raster import NODATA, open_raster, resample_match, sample_points, write_cog


def _grid(res, n, crs="EPSG:32631"):
    x = np.arange(n) * res + res / 2
    y = (np.arange(n) * res + res / 2)[::-1]
    xx, _ = np.meshgrid(x, y)
    return xr.DataArray(100.0 + 0.25 * xx, coords={"y": y, "x": x}, dims=("y", "x")).rio.write_crs(
        crs
    )


def test_bilinear_sampling_matches_the_analytic_surface(sloping_dtm):
    values = sample_points(sloping_dtm, np.array([10.0, 50.0]), np.array([50.0, 50.0]))
    assert values == pytest.approx([102.5, 112.5], abs=0.01)


def test_sampling_outside_the_raster_gives_nan(sloping_dtm):
    assert np.isnan(sample_points(sloping_dtm, np.array([500.0]), np.array([500.0]))[0])


def test_sampling_an_empty_array_returns_an_empty_array(sloping_dtm):
    assert sample_points(sloping_dtm, np.array([]), np.array([])).size == 0


def test_sampling_rejects_mismatched_shapes(sloping_dtm):
    with pytest.raises(ValueError, match="share a shape"):
        sample_points(sloping_dtm, np.array([1.0, 2.0]), np.array([1.0]))


def test_sampling_preserves_input_shape(sloping_dtm):
    xs = np.full((2, 3), 50.0)
    assert sample_points(sloping_dtm, xs, xs).shape == (2, 3)


def test_upsampling_a_coarse_dem_beyond_the_limit_is_refused():
    """Pitfall 4: a 30 m DEM interpolated to 0.5 m is not fine terrain."""
    coarse = _grid(res=30.0, n=20)
    fine = _grid(res=0.5, n=100)
    with pytest.raises(ValueError, match="refusing to upsample"):
        resample_match(coarse, fine)


def test_modest_upsampling_within_the_limit_is_allowed():
    coarse = _grid(res=2.0, n=50)
    fine = _grid(res=1.0, n=100)
    assert resample_match(coarse, fine).rio.resolution()[0] == pytest.approx(1.0)


def test_spline_upsampling_is_refused_even_within_the_limit():
    coarse = _grid(res=2.0, n=50)
    fine = _grid(res=1.0, n=100)
    with pytest.raises(ValueError, match="invents detail"):
        resample_match(coarse, fine, resampling="cubic_spline")


def test_downsampling_is_always_allowed():
    fine = _grid(res=0.5, n=200)
    coarse = _grid(res=10.0, n=10)
    assert resample_match(fine, coarse) is not None


def test_cog_round_trips_with_nodata_preserved(tmp_path, sloping_dtm):
    holed = sloping_dtm.where(sloping_dtm.x > 10.0)
    path = write_cog(holed, tmp_path / "dtm.tif")
    reopened = open_raster(path)

    assert reopened.rio.nodata == NODATA or np.isnan(reopened.rio.nodata)
    # The hole stays a hole: nodata must not round-trip as 0 m elevation.
    assert np.isnan(reopened.sel(x=5.25, y=50.25, method="nearest").item())
    assert reopened.sel(x=50.25, y=50.25, method="nearest").item() == pytest.approx(112.6, abs=0.5)


def test_writing_a_raster_without_a_crs_is_refused(tmp_path):
    bare = xr.DataArray(np.zeros((4, 4)), coords={"y": range(4), "x": range(4)}, dims=("y", "x"))
    with pytest.raises(ValueError, match="no CRS"):
        write_cog(bare, tmp_path / "x.tif")


def test_clip_honours_the_geometry_crs(tmp_path, sloping_dtm):
    from alger3d.raster import clip_to

    area = gpd.GeoDataFrame({"a": [1]}, geometry=[box(20, 20, 40, 40)], crs="EPSG:32631")
    clipped = clip_to(sloping_dtm, area)
    assert clipped.rio.bounds()[0] >= 19.0
    assert clipped.rio.bounds()[2] <= 41.0
