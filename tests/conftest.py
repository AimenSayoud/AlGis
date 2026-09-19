"""Shared fixtures. Everything here is synthetic: no network, no credentials, no data."""

from __future__ import annotations

import numpy as np
import pytest

from alger3d.config import load_config


@pytest.fixture(scope="session")
def cfg():
    """The real project configuration, read-only."""
    return load_config()


@pytest.fixture
def tmp_cfg(tmp_path, cfg):
    """A configuration rooted in a temporary directory, for tests that write files."""
    import shutil

    from alger3d.config import load_config as _load

    (tmp_path / "config").mkdir()
    shutil.copy(cfg.source, tmp_path / "config" / "config.yaml")
    (tmp_path / "pyproject.toml").write_text("[project]\nname='alger3d-test'\n")
    return _load(root=tmp_path)


@pytest.fixture
def sloping_dtm():
    """A 100 m x 100 m terrain at 0.5 m resolution rising 25 % towards the east.

    Elevation is ``100 + 0.25 * x`` metres, so every expected value in the terrain and
    height tests can be computed by hand rather than recorded from a previous run.
    """
    import rioxarray  # noqa: F401 - registers the .rio accessor
    import xarray as xr

    res, n, slope = 0.5, 200, 0.25
    x = np.arange(n) * res + res / 2
    y = (np.arange(n) * res + res / 2)[::-1]
    xx, _ = np.meshgrid(x, y)
    da = xr.DataArray(100.0 + slope * xx, coords={"y": y, "x": x}, dims=("y", "x"))
    return da.rio.write_crs("EPSG:32631")


@pytest.fixture
def square_building():
    """A 20 m square footprint sitting on the sloping DTM, from x=40 to x=60."""
    import geopandas as gpd
    from shapely.geometry import box

    return gpd.GeoDataFrame({"bid": ["a"]}, geometry=[box(40, 40, 60, 60)], crs="EPSG:32631")


@pytest.fixture
def terrace_row():
    """Two rows of three 10 m houses, sharing party walls, across a 3 m alley."""
    import geopandas as gpd
    from shapely.geometry import box

    south = [box(x, 0, x + 10, 10) for x in (0, 10, 20)]
    north = [box(x, 13, x + 10, 23) for x in (0, 10, 20)]
    return gpd.GeoDataFrame({"bid": list("abcdef")}, geometry=south + north, crs="EPSG:32631")
