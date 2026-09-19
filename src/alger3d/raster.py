"""Raster input/output, clipping, resampling and point sampling.

Two rules from the project plan are implemented here rather than left to discipline:

* 30 m DEMs are never spline-upsampled and passed off as fine terrain
  (:func:`resample_match` defaults to bilinear and refuses cubic-spline upsampling
  beyond a configurable factor).
* Cloud-Optimised GeoTIFFs are written with an explicit nodata value of -9999 and
  float32 data, so nodata never round-trips as 0 m elevation.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np
import rioxarray  # noqa: F401 - registers the .rio accessor on xarray objects

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import xarray as xr

__all__ = [
    "NODATA",
    "clip_to",
    "open_raster",
    "resample_match",
    "sample_points",
    "write_cog",
]

#: Project-wide raster nodata value. Chosen well outside any plausible elevation.
NODATA = -9999.0

#: Upsampling beyond this factor is refused: it invents detail the source does not have.
MAX_UPSAMPLE_FACTOR = 4.0


def open_raster(path: str | Path, masked: bool = True) -> xr.DataArray:
    """Open a single-band raster as a 2D DataArray with its CRS attached.

    Args:
        path: Raster file.
        masked: Convert nodata to NaN (the default; keeps arithmetic honest).

    Returns:
        A 2D ``xarray.DataArray`` with ``rio`` accessors available.

    Raises:
        ValueError: if the file has more than one band.
    """
    import rioxarray  # noqa: F401 - registers the .rio accessor
    import xarray as xr

    da = xr.open_dataarray(path, engine="rasterio", mask_and_scale=masked)
    if "band" in da.dims:
        if da.sizes["band"] != 1:
            raise ValueError(f"{path} has {da.sizes['band']} bands; open_raster handles one")
        da = da.squeeze("band", drop=True)
    return da


def clip_to(
    da: xr.DataArray,
    geometry: gpd.GeoDataFrame | gpd.GeoSeries,
    target_crs: str | None = None,
    resampling: str = "bilinear",
) -> xr.DataArray:
    """Reproject a raster to *target_crs* and clip it to *geometry*.

    Args:
        da: Source raster.
        geometry: Clipping geometry; its CRS is honoured, not assumed.
        target_crs: Output CRS. Defaults to the geometry's CRS.
        resampling: Resampling method name from ``rasterio.enums.Resampling``.

    Returns:
        The clipped raster in *target_crs*.
    """
    from rasterio.enums import Resampling

    target_crs = target_crs or str(geometry.crs)
    out = da.rio.reproject(target_crs, resampling=Resampling[resampling])
    clip_geoms = geometry.to_crs(target_crs)
    geoms = clip_geoms.geometry if hasattr(clip_geoms, "geometry") else clip_geoms
    return out.rio.clip(geoms.values, target_crs, drop=True, all_touched=True)


def resample_match(
    source: xr.DataArray,
    template: xr.DataArray,
    resampling: str = "bilinear",
    max_upsample: float = MAX_UPSAMPLE_FACTOR,
) -> xr.DataArray:
    """Resample *source* onto the grid of *template*.

    Args:
        source: Raster to resample.
        template: Raster whose grid, CRS and extent define the output.
        resampling: Method name from ``rasterio.enums.Resampling``.
        max_upsample: Refuse to upsample by more than this factor. A 30 m DEM
            interpolated onto a 0.5 m grid is not fine terrain, and treating it as
            such is the classic way to invent slope detail that is not there.

    Raises:
        ValueError: if the requested upsampling exceeds *max_upsample*, or if a
            spline method is requested while upsampling at all.
    """
    from rasterio.enums import Resampling

    src_res = abs(source.rio.resolution()[0])
    dst_res = abs(template.rio.resolution()[0])
    factor = src_res / dst_res if dst_res else 1.0
    if factor > max_upsample:
        raise ValueError(
            f"refusing to upsample {src_res:.2f} m data onto a {dst_res:.2f} m grid "
            f"(factor {factor:.1f} > {max_upsample}); resample the analysis instead"
        )
    if factor > 1.0 and resampling in {"cubic_spline", "lanczos"}:
        raise ValueError(
            f"{resampling} upsampling invents detail the source does not have; "
            "use 'bilinear' or work at the source resolution"
        )
    return source.rio.reproject_match(template, resampling=Resampling[resampling])


def sample_points(
    da: xr.DataArray, x: np.ndarray, y: np.ndarray, method: str = "linear"
) -> np.ndarray:
    """Sample a raster at map coordinates.

    Args:
        da: Raster with ``x``/``y`` coordinates in the same CRS as the points.
        x: Easting values, in the raster's CRS.
        y: Northing values, in the raster's CRS.
        method: ``"linear"`` for bilinear interpolation (default) or ``"nearest"``.

    Returns:
        A float array of sampled values, NaN outside the raster or over nodata.
    """
    import xarray as xr

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if x.shape != y.shape:
        raise ValueError(f"x and y must share a shape; got {x.shape} and {y.shape}")
    if x.size == 0:
        return np.empty(0, dtype=float)

    idx = xr.DataArray(x.ravel(), dims="points")
    idy = xr.DataArray(y.ravel(), dims="points")
    sampled = da.interp(x=idx, y=idy, method=method, kwargs={"fill_value": np.nan})
    return np.asarray(sampled.values, dtype=float).reshape(x.shape)


def write_cog(
    da: xr.DataArray,
    path: str | Path,
    nodata: float = NODATA,
    dtype: str = "float32",
    compress: str = "DEFLATE",
    overviews: bool = True,
) -> Path:
    """Write a Cloud-Optimised GeoTIFF with explicit nodata.

    Args:
        da: Raster to write; must carry a CRS.
        path: Destination file.
        nodata: Nodata value stored in the file. NaN in the array is written as this.
        dtype: Output data type.
        compress: GeoTIFF compression.
        overviews: Build internal overviews (required for true COG structure).

    Returns:
        The path written.

    Raises:
        ValueError: if the raster has no CRS — an undated, unreferenced raster is
            indistinguishable from a mistake.
    """
    if da.rio.crs is None:
        raise ValueError("refusing to write a raster with no CRS")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    out = da.astype(dtype)
    out = out.rio.write_nodata(nodata, encoded=False)
    out = out.fillna(nodata)
    kwargs: dict[str, Any] = {
        "driver": "COG",
        "compress": compress,
        "dtype": dtype,
        "nodata": nodata,
    }
    if overviews:
        kwargs["overview_resampling"] = "average"
    out.rio.to_raster(path, **kwargs)
    return path
