"""Footprint morphometrics — the predictors behind RQ1.

The research question is *why* global height products fail in a medina, so the failure
has to be explained by something measurable. These are the candidate explanations, all
computed from open vector data alone:

* ``compactness`` — how far the footprint is from a circle. Casbah blocks are ragged.
* ``shared_wall_ratio`` — share of the perimeter that is a party wall. Near 1 in a
  medina, near 0 for a detached modern block.
* ``w_gap`` — median distance from the façade to the nearest other building: a proxy
  for street or courtyard width. Note it measures the gap to the *facing building*, not
  the legal street width, and it is reported as such.
* ``hw_ratio`` — the urban-canyon ratio, height over gap width. For diagnostics it must
  be computed with the *reference* height, otherwise the predictor contains the very
  error being modelled.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import pandas as pd

__all__ = [
    "compactness",
    "hw_ratio",
    "merged_block_flag",
    "morphometrics_frame",
    "shared_wall_and_gap",
]


def compactness(gdf: gpd.GeoDataFrame) -> np.ndarray:
    """Iso-perimetric quotient ``4πA / P²``: 1.0 for a circle, ~0.79 for a square.

    Returns:
        Dimensionless array; NaN where the perimeter is zero.
    """
    area = gdf.geometry.area.to_numpy(dtype=float)
    perimeter = gdf.geometry.length.to_numpy(dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = 4.0 * np.pi * area / perimeter**2
    return np.where(perimeter > 0, out, np.nan)


def _ring_samples(geom, step_m: float):
    """Return midpoints and outward unit normals of a footprint's densified boundary.

    The exterior ring is forced counter-clockwise, so for a segment running ``(dx, dy)``
    the outward normal is ``(dy, -dx)``. Sampling at segment midpoints rather than
    vertices keeps every sample on a façade rather than on a corner, where the outward
    direction is ambiguous.
    """
    import numpy as np
    from shapely import get_coordinates, segmentize
    from shapely.geometry.polygon import orient

    poly = geom if geom.geom_type == "Polygon" else max(geom.geoms, key=lambda p: p.area)
    ring = orient(poly, sign=1.0).exterior
    coords = get_coordinates(segmentize(ring, step_m))
    p0, p1 = coords[:-1], coords[1:]
    mid = (p0 + p1) / 2.0
    d = p1 - p0
    length = np.hypot(d[:, 0], d[:, 1])
    keep = length > 0
    mid, d, length = mid[keep], d[keep], length[keep]
    normals = np.column_stack([d[:, 1], -d[:, 0]]) / length[:, None]
    return mid, normals


def shared_wall_and_gap(
    gdf: gpd.GeoDataFrame,
    step_m: float = 2.0,
    tol_m: float = 0.5,
    gap_max_m: float = 40.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Measure party walls and street-canyon width for every footprint.

    Each boundary is densified to *step_m* and sampled at segment midpoints. For each
    sample:

    * the distance to the nearest *other* building decides whether it is a party wall
      (closer than *tol_m*);
    * for the remaining, open façade samples, a ray is cast along the **outward
      normal** and the distance to the first building it meets is recorded.

    Casting along the normal is what makes ``w_gap`` a canyon width rather than a
    nearest-neighbour distance. Measuring to the nearest building in any direction
    would report the house next door in the same terrace — typically a couple of
    metres — instead of the street the façade actually faces.

    Args:
        gdf: Footprints in a metric CRS. Pass the **buffered** building set so that
            buildings at the AOI edge still see their neighbours.
        step_m: Boundary sampling interval, in metres.
        tol_m: Distance below which two façades count as sharing a wall, in metres.
        gap_max_m: Ray length and ceiling for the gap, in metres. A façade that faces
            open ground gets exactly this value rather than infinity.

    Returns:
        ``(shared_wall_ratio, w_gap)``: a dimensionless share in [0, 1] and a distance
        in metres. ``w_gap`` is the median over the open façade samples whose normal
        ray reaches another building; a footprint facing only open ground gets
        *gap_max_m*, and a fully enclosed one, every sample of which is a party wall,
        gets 0.0.
    """
    from shapely import STRtree, distance, points
    from shapely.geometry import LineString

    geoms = gdf.geometry.to_numpy()
    n = len(geoms)
    shared = np.full(n, np.nan)
    gap = np.full(n, np.nan)
    if n == 0:
        return shared, gap

    tree = STRtree(geoms)
    eps = min(tol_m, 0.05)

    for i, geom in enumerate(geoms):
        mid, normals = _ring_samples(geom, step_m)
        if mid.shape[0] == 0:
            continue
        samples = points(mid)
        neighbours = [j for j in tree.query(geom.buffer(gap_max_m)) if j != i]
        if not neighbours:
            shared[i], gap[i] = 0.0, gap_max_m
            continue

        nearest = np.min(np.stack([distance(samples, geoms[j]) for j in neighbours]), axis=0)
        is_wall = nearest < tol_m
        shared[i] = float(is_wall.mean())

        open_idx = np.flatnonzero(~is_wall)
        if open_idx.size == 0:
            gap[i] = 0.0
            continue

        # Cast each open façade sample along its outward normal and keep the hits.
        # Samples that meet nothing within gap_max face open ground, not a canyon;
        # counting them would pull the median to the ceiling and hide a real alley.
        widths: list[float] = []
        for s in open_idx:
            start = mid[s] + normals[s] * eps
            ray = LineString([start, mid[s] + normals[s] * gap_max_m])
            origin = points(mid[s])
            best = np.inf
            for j in tree.query(ray):
                if j == i:
                    continue
                hit = ray.intersection(geoms[j])
                if not hit.is_empty:
                    best = min(best, float(hit.distance(origin)))
            if np.isfinite(best):
                widths.append(best)
        gap[i] = float(np.median(widths)) if widths else gap_max_m

    return shared, gap


def hw_ratio(height_m: np.ndarray, w_gap_m: np.ndarray, w_min_m: float = 1.0) -> np.ndarray:
    """Urban-canyon ratio: height divided by gap width, both in metres.

    Args:
        height_m: Building heights. For RQ1 diagnostics pass the **reference** height,
            never a modelled one, or the predictor absorbs the error being explained.
        w_gap_m: Gap widths from :func:`shared_wall_and_gap`.
        w_min_m: Floor applied to the gap so that a 0 m alley does not produce infinity.

    Returns:
        Dimensionless ratio.
    """
    return np.asarray(height_m, dtype=float) / np.maximum(np.asarray(w_gap_m, dtype=float), w_min_m)


def merged_block_flag(
    gdf: gpd.GeoDataFrame,
    district_col: str,
    medina_district: str,
    area_threshold_m2: float,
) -> np.ndarray:
    """Flag footprints that are probably several houses digitised as one block.

    In the Casbah, adjoining houses share walls and are frequently captured as a single
    large polygon. Those polygons break the "one height per building" assumption, so
    they are flagged, analysed at block level, and used as a diagnostic predictor —
    they are not silently split.

    Returns:
        Boolean array, True where the footprint is in *medina_district* and larger than
        *area_threshold_m2*.
    """
    in_medina = (gdf[district_col] == medina_district).to_numpy()
    large = gdf.geometry.area.to_numpy(dtype=float) > area_threshold_m2
    return in_medina & large


def morphometrics_frame(
    gdf: gpd.GeoDataFrame,
    id_col: str = "bid",
    step_m: float = 2.0,
    tol_m: float = 0.5,
    gap_max_m: float = 40.0,
) -> pd.DataFrame:
    """Compute the full morphometric predictor set for a footprint layer.

    Returns:
        A DataFrame indexed like *gdf* with ``area_m2``, ``perimeter_m``,
        ``compactness``, ``shared_wall_ratio`` and ``w_gap``, plus the id column.
    """
    import pandas as pd

    shared, gap = shared_wall_and_gap(gdf, step_m=step_m, tol_m=tol_m, gap_max_m=gap_max_m)
    return pd.DataFrame(
        {
            id_col: gdf[id_col].to_numpy(),
            "area_m2": gdf.geometry.area.to_numpy(dtype=float),
            "perimeter_m": gdf.geometry.length.to_numpy(dtype=float),
            "compactness": compactness(gdf),
            "shared_wall_ratio": shared,
            "w_gap": gap,
        },
        index=gdf.index,
    )
