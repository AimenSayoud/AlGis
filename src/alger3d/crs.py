"""Coordinate reference systems and vertical datums.

The single most likely fatal error in this project is a datum mix-up. Over Algiers the
EGM2008 geoid sits roughly 40 m above the WGS84 ellipsoid, so confusing the two turns a
15 m building into a 55 m one without anything crashing.

Two rules are enforced here rather than remembered:

1. Absolute elevations are **EGM2008 orthometric** internally. Ellipsoidal values carry
   an ``_ell`` suffix and are converted explicitly.
2. :func:`ell_to_egm08` raises if PROJ has no EGM2008 grid. A missing grid must stop the
   run, never silently degrade to an identity transform.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd

__all__ = [
    "ELLIPSOIDAL_SUFFIX",
    "CRSError",
    "GeoidGridMissingError",
    "assert_crs",
    "egm08_to_ell",
    "ell_to_egm08",
    "geoid_grid_available",
    "geoid_separation",
    "is_ellipsoidal_column",
    "to_crs",
]

#: WGS84 geographic 3D — the datum ICESat-2 and most GNSS products use.
CRS_ELLIPSOIDAL_3D = "EPSG:4979"
#: WGS84 horizontal + EGM2008 height — the project's internal vertical datum.
CRS_ORTHOMETRIC_3D = "EPSG:4326+3855"
#: Column-name suffix marking an ellipsoidal elevation.
ELLIPSOIDAL_SUFFIX = "_ell"


class CRSError(RuntimeError):
    """Raised when data arrives in an unexpected coordinate reference system."""


class GeoidGridMissingError(RuntimeError):
    """Raised when PROJ cannot perform the EGM2008 transformation.

    Install the grids with ``conda install -c conda-forge proj-data``, or allow PROJ to
    fetch them (``pyproj.network.set_network_enabled(True)``). Do not work around this
    by skipping the conversion.
    """


def is_ellipsoidal_column(name: str) -> bool:
    """Return True if a column name marks an ellipsoidal elevation (``*_ell``)."""
    return name.endswith(ELLIPSOIDAL_SUFFIX)


def assert_crs(obj: Any, expected: str, what: str = "data") -> None:
    """Fail unless *obj* declares the *expected* CRS.

    Accepts anything exposing ``.crs`` (GeoDataFrame, GeoSeries) or ``.rio.crs``
    (xarray DataArray), and plain CRS-like values.

    Raises:
        CRSError: if the CRS is missing or different.
    """
    from pyproj import CRS

    crs = getattr(obj, "crs", None)
    if crs is None and hasattr(obj, "rio"):
        crs = obj.rio.crs
    if crs is None:
        crs = obj if isinstance(obj, str | int | CRS) else None
    if crs is None:
        raise CRSError(f"{what} declares no CRS; expected {expected}")
    if not CRS.from_user_input(crs).equals(CRS.from_user_input(expected)):
        raise CRSError(f"{what} is in {CRS.from_user_input(crs).srs}, expected {expected}")


def to_crs(gdf: gpd.GeoDataFrame, target: str, what: str = "vectors") -> gpd.GeoDataFrame:
    """Reproject vectors to *target*, refusing data that declares no CRS.

    ``GeoDataFrame.to_crs`` on a CRS-less frame raises a bare ``ValueError``; this wraps
    it in a message that names the offending layer.
    """
    if gdf.crs is None:
        raise CRSError(f"{what} has no CRS set; refusing to guess")
    return gdf.to_crs(target)


def _transformer(source: str, target: str):
    from pyproj import Transformer

    return Transformer.from_crs(source, target, always_xy=True)


def geoid_grid_available() -> bool:
    """Return True if PROJ can transform ellipsoidal to EGM2008 heights.

    Checks by transforming a point over Algiers and requiring a separation of at least
    1 m: PROJ silently returns the input height when no grid is found, and the real
    separation there is around 40 m, so a near-zero shift means the grid is absent.
    """
    try:
        separation = geoid_separation(3.06, 36.78)
    except Exception:
        return False
    return bool(np.isfinite(separation) and abs(separation) > 1.0)


def geoid_separation(lon: float, lat: float) -> float:
    """Return the EGM2008 geoid separation N = h_ellipsoidal - H_orthometric, in metres.

    Positive over Algiers (the geoid lies above the ellipsoid there).
    """
    tf = _transformer(CRS_ELLIPSOIDAL_3D, CRS_ORTHOMETRIC_3D)
    _, _, h_ortho = tf.transform(lon, lat, 0.0)
    return 0.0 - h_ortho


def _convert(
    lon: np.ndarray, lat: np.ndarray, z: np.ndarray, source: str, target: str, direction: str
) -> np.ndarray:
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    z = np.asarray(z, dtype=float)
    if not (lon.shape == lat.shape == z.shape):
        raise ValueError(
            f"lon, lat and z must share a shape; got {lon.shape}, {lat.shape}, {z.shape}"
        )
    if not geoid_grid_available():
        raise GeoidGridMissingError(
            f"PROJ cannot convert {direction}: the EGM2008 grid is missing. "
            "Install it with `conda install -c conda-forge proj-data` or enable "
            "pyproj's network grid access. Refusing to return unconverted heights, "
            "which would be wrong by roughly 40 m over Algiers."
        )
    _, _, out = _transformer(source, target).transform(lon, lat, z)
    return np.asarray(out, dtype=float)


def ell_to_egm08(lon: np.ndarray, lat: np.ndarray, z_ell: np.ndarray) -> np.ndarray:
    """Convert WGS84 ellipsoidal heights to EGM2008 orthometric heights.

    Args:
        lon: Longitudes in degrees (WGS84).
        lat: Latitudes in degrees (WGS84).
        z_ell: Ellipsoidal heights in metres, same shape as *lon* and *lat*.

    Returns:
        Orthometric heights in metres, EGM2008.

    Raises:
        GeoidGridMissingError: if PROJ has no EGM2008 grid.
    """
    return _convert(
        lon, lat, z_ell, CRS_ELLIPSOIDAL_3D, CRS_ORTHOMETRIC_3D, "ellipsoidal → EGM2008"
    )


def egm08_to_ell(lon: np.ndarray, lat: np.ndarray, z_egm: np.ndarray) -> np.ndarray:
    """Convert EGM2008 orthometric heights to WGS84 ellipsoidal heights.

    Needed for renderers that expect ellipsoidal Z, such as CesiumJS.

    Raises:
        GeoidGridMissingError: if PROJ has no EGM2008 grid.
    """
    return _convert(
        lon, lat, z_egm, CRS_ORTHOMETRIC_3D, CRS_ELLIPSOIDAL_3D, "EGM2008 → ellipsoidal"
    )
