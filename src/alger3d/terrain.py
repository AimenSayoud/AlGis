"""Terrain attributes under each building.

On a 25 % slope a 20 m footprint spans 5 m of ground. "The" ground elevation of a
building is therefore a choice, and the choice drives every height downstream:

* ``z_base`` — a low quantile of terrain sampled along the densified footprint
  boundary. This is the downhill façade foot, the elevation a person standing at the
  building would call its base.
* ``z_ground_centroid`` — terrain at the footprint centroid. This is what MapLibre uses
  when it places an extrusion, so render heights must be relative to it.
* ``ground_range`` — the full terrain drop across the footprint; the honest measure of
  how much the "one height per building" abstraction is costing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from alger3d.raster import sample_points

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import xarray as xr
    from shapely.geometry.base import BaseGeometry

__all__ = [
    "TerrainAttributes",
    "base_attributes",
    "basement_exceeded",
    "boundary_z",
    "slope_aspect",
]


def _outer_ring(geom: BaseGeometry):
    """Return the exterior ring of a polygon, or of the largest part of a multipolygon."""
    if geom.geom_type == "Polygon":
        return geom.exterior
    if geom.geom_type == "MultiPolygon":
        return max(geom.geoms, key=lambda p: p.area).exterior
    raise TypeError(f"expected Polygon or MultiPolygon, got {geom.geom_type}")


def boundary_z(geom: BaseGeometry, dtm: xr.DataArray, step_m: float = 2.0) -> np.ndarray:
    """Sample terrain elevations along a footprint boundary.

    The ring is densified to *step_m* so that a long straight façade on a slope is
    sampled along its whole length, not only at its two corners.

    Args:
        geom: Footprint polygon, in the same CRS as *dtm*.
        dtm: Terrain model.
        step_m: Maximum spacing between samples, in metres.

    Returns:
        Finite elevations in metres (EGM2008); empty if the footprint falls off the DTM.
    """
    from shapely import get_coordinates, segmentize

    xy = get_coordinates(segmentize(_outer_ring(geom), step_m))
    z = sample_points(dtm, xy[:, 0], xy[:, 1])
    return z[np.isfinite(z)]


@dataclass(frozen=True)
class TerrainAttributes:
    """Per-building terrain attributes, all in metres (EGM2008).

    Attributes:
        z_base: Low quantile of boundary terrain — the downhill façade foot.
        z_min: Lowest boundary elevation.
        z_max: Highest boundary elevation.
        z_ground_centroid: Terrain at the footprint centroid (MapLibre's reference).
        ground_range: ``z_max - z_min``, the terrain drop across the footprint.
    """

    z_base: np.ndarray
    z_min: np.ndarray
    z_max: np.ndarray
    z_ground_centroid: np.ndarray
    ground_range: np.ndarray

    def to_frame(self, index=None):
        """Return the attributes as a DataFrame, optionally indexed by building id."""
        import pandas as pd

        return pd.DataFrame(
            {
                "z_base": self.z_base,
                "z_min": self.z_min,
                "z_max": self.z_max,
                "z_ground_centroid": self.z_ground_centroid,
                "ground_range": self.ground_range,
            },
            index=index,
        )


def base_attributes(
    gdf: gpd.GeoDataFrame, dtm: xr.DataArray, step_m: float = 2.0, q: float = 0.05
) -> TerrainAttributes:
    """Compute terrain attributes for every footprint.

    Args:
        gdf: Footprints, in the same CRS as *dtm*.
        dtm: Terrain model (a DTM for the research variant, GLO-30 DSM for the open one).
        step_m: Boundary sampling interval in metres.
        q: Quantile used for ``z_base``; 0.05 resists a single spurious low sample
            while still landing on the downhill side.

    Returns:
        A :class:`TerrainAttributes` with one entry per footprint, NaN where the
        footprint falls outside the terrain model.
    """
    n = len(gdf)
    z_base = np.full(n, np.nan)
    z_min = np.full(n, np.nan)
    z_max = np.full(n, np.nan)

    for i, geom in enumerate(gdf.geometry.to_numpy()):
        z = boundary_z(geom, dtm, step_m)
        if z.size:
            z_base[i] = np.quantile(z, q)
            z_min[i] = z.min()
            z_max[i] = z.max()

    centroids = gdf.geometry.centroid
    z_centroid = sample_points(dtm, centroids.x.to_numpy(), centroids.y.to_numpy())

    return TerrainAttributes(
        z_base=z_base,
        z_min=z_min,
        z_max=z_max,
        z_ground_centroid=np.asarray(z_centroid, dtype=float),
        ground_range=z_max - z_min,
    )


def slope_aspect(dtm: xr.DataArray) -> tuple[xr.DataArray, xr.DataArray]:
    """Compute slope and aspect from a terrain model at its native resolution.

    Computed on the source grid deliberately: interpolating a 30 m DEM to a finer grid
    first would produce smooth, plausible and wrong slope values.

    Args:
        dtm: Terrain model with north-up orientation (decreasing ``y``).

    Returns:
        ``(slope_deg, aspect_deg)``. Slope is 0° on flat ground and 90° on a wall.
        Aspect is the compass bearing of the downslope direction, 0° = north,
        increasing clockwise.
    """
    res_x, res_y = dtm.rio.resolution()
    # np.gradient returns d/drow, d/dcol; rows run north→south, so flip the sign of dz/dy.
    dz_drow, dz_dcol = np.gradient(dtm.values, abs(res_y), abs(res_x))
    dz_dx = dz_dcol
    dz_dy = -dz_drow

    slope = np.degrees(np.arctan(np.hypot(dz_dx, dz_dy)))
    aspect = (np.degrees(np.arctan2(-dz_dx, -dz_dy)) + 360.0) % 360.0
    aspect = np.where(np.hypot(dz_dx, dz_dy) < 1e-12, np.nan, aspect)

    return dtm.copy(data=slope), dtm.copy(data=aspect)


def basement_exceeded(
    z_ground_centroid: np.ndarray, z_min: np.ndarray, basement_m: float = 10.0
) -> np.ndarray:
    """Flag buildings whose downhill terrain drop exceeds MapLibre's basement.

    MapLibre extrudes from 10 m below terrain at the centroid when the base is 0. Where
    the ground falls further than that across the footprint, the renderer shows a gap
    under the downhill façade. These buildings are listed rather than fudged; the
    CityJSON model, which carries absolute ``z_base``, remains correct for them.

    Args:
        z_ground_centroid: Terrain at each centroid, in metres.
        z_min: Lowest boundary terrain elevation, in metres.
        basement_m: MapLibre's automatic basement depth, in metres.

    Returns:
        Boolean array; False where either input is NaN.
    """
    drop = np.asarray(z_ground_centroid, dtype=float) - np.asarray(z_min, dtype=float)
    return np.where(np.isfinite(drop), drop > basement_m, False)
