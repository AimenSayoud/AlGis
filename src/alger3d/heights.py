"""Per-source building heights, the ensemble, and render heights.

Three rules from the project plan live here because getting them wrong is silent:

1. **Roofs come from ``DTM + h``, never ``z_base + h``.** Height rasters such as Google
   Open Buildings 2.5D give height above local ground *per pixel*. Adding them to the
   terrain under that pixel gives an absolute roof surface; adding them to a single
   building-wide base elevation smears the terrain slope into the roof.
2. **Roof statistics are taken over an eroded core.** A footprint's outer metre
   straddles the façade, where a 4 m-effective-resolution raster mixes roof and street.
   Eroding inward before the zonal statistic removes that mixed ring — and the erosion
   distance is a tuned parameter, not a guess.
3. **Render height is relative to terrain at the centroid.** MapLibre extrudes from
   terrain sampled at the polygon centroid, so ``render_h = z_roof - z_ground_centroid``
   using the same DEM that produced the terrain tiles. The authoritative geometry is
   the CityJSON solid with absolute ``z_base``/``z_roof``; ``render_h`` exists only to
   make a renderer agree with it.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import pandas as pd
    import xarray as xr

__all__ = [
    "EnsembleResult",
    "absolute_roof_raster",
    "clip_height",
    "ensemble",
    "height_from_levels",
    "render_height_maplibre",
    "robust_core",
    "roof_from_zonal",
    "zonal",
]


def robust_core(gdf: gpd.GeoDataFrame, erode_m: float, min_core_area_m2: float) -> gpd.GeoDataFrame:
    """Shrink footprints inward to isolate the roof plateau.

    Args:
        gdf: Footprints in a metric CRS.
        erode_m: Inward buffer distance in metres. 0 disables erosion.
        min_core_area_m2: Below this, the eroded core is considered to have collapsed
            and the original footprint is kept instead.

    Returns:
        A copy of *gdf* with eroded geometry and a boolean ``flag_eroded_fallback``
        column marking the buildings that kept their original footprint — typically the
        small, narrow Casbah houses, for which the flag is itself a finding.
    """
    out = gdf.copy()
    if erode_m <= 0:
        out["flag_eroded_fallback"] = False
        return out

    core = gdf.geometry.buffer(-erode_m)
    collapsed = core.is_empty | core.isna() | (core.area < min_core_area_m2)
    out["geometry"] = core.where(~collapsed, gdf.geometry)
    out["flag_eroded_fallback"] = collapsed.to_numpy()
    return out


def absolute_roof_raster(h_da: xr.DataArray, dtm_da: xr.DataArray) -> xr.DataArray:
    """Turn a height-above-ground raster into an absolute roof-elevation raster.

    ``z_abs(x, y) = DTM(x, y) + h(x, y)``, with the terrain bilinearly resampled onto
    the height grid. See rule 1 in the module docstring.

    Args:
        h_da: Height above ground, in metres.
        dtm_da: Terrain elevation, in metres (EGM2008), any resolution.

    Returns:
        Absolute roof elevation on the grid of *h_da*, in metres (EGM2008).
    """
    from rasterio.enums import Resampling

    terrain = dtm_da.rio.reproject_match(h_da, resampling=Resampling.bilinear)
    return h_da + terrain


def zonal(
    raster: xr.DataArray,
    gdf: gpd.GeoDataFrame,
    ops: list[str],
    id_col: str = "bid",
) -> pd.DataFrame:
    """Zonal statistics with area-weighted pixel coverage.

    Uses ``exactextract``, which weights boundary pixels by the fraction of their area
    inside the polygon — the difference matters when a Casbah house is four pixels wide.

    Args:
        raster: Values to summarise.
        gdf: Zones, in the raster's CRS.
        ops: exactextract operation names, e.g. ``["median", "quantile(q=0.75)", "count"]``.
        id_col: Identifier column carried through to the result.

    Returns:
        One row per zone, with *id_col* plus one column per operation.
    """
    from exactextract import exact_extract

    return exact_extract(
        raster,
        gdf[[id_col, "geometry"]],
        ops,
        include_cols=[id_col],
        output="pandas",
    )


def roof_from_zonal(
    z_roof_stat: np.ndarray, z_base: np.ndarray, min_h: float, max_h: float
) -> np.ndarray:
    """Convert an absolute roof statistic into a height above ground, with clipping.

    Args:
        z_roof_stat: Absolute roof elevation per building, in metres.
        z_base: Base elevation per building, in metres, same datum.
        min_h: Minimum plausible building height, in metres.
        max_h: Maximum plausible building height, in metres.

    Returns:
        Heights above ground in metres; NaN where the result is implausible, so that an
        obviously broken value never reaches the ensemble as if it were data.
    """
    h = np.asarray(z_roof_stat, dtype=float) - np.asarray(z_base, dtype=float)
    return clip_height(h, min_h, max_h)


def clip_height(h: np.ndarray, min_h: float, max_h: float) -> np.ndarray:
    """Return heights outside ``[min_h, max_h]`` as NaN.

    Values are discarded rather than clamped: a 300 m result in this AOI is a
    processing failure, and clamping it to 120 m would hide that.
    """
    h = np.asarray(h, dtype=float)
    return np.where((h >= min_h) & (h <= max_h), h, np.nan)


def height_from_levels(
    levels: np.ndarray,
    floor_height_m: float = 3.0,
    ground_floor_extra_m: float = 0.0,
    parapet_m: float = 0.0,
) -> np.ndarray:
    """Convert a storey count into a height in metres.

    Used both for OSM ``building:levels`` and for the P6a street-level reference, so
    that the two use exactly the same conversion and any bias in it is shared.

    Args:
        levels: Storey counts, may contain NaN.
        floor_height_m: Height of a typical storey.
        ground_floor_extra_m: Additional height for a taller commercial ground floor.
        parapet_m: Roof parapet or plant-room allowance.

    Returns:
        Heights in metres; NaN where the storey count is missing.
    """
    n = np.asarray(levels, dtype=float)
    return n * floor_height_m + ground_floor_extra_m + parapet_m


@dataclass(frozen=True)
class EnsembleResult:
    """Per-building ensemble height, spread and support.

    Attributes:
        h_ens: Ensemble height above ground, in metres.
        h_sd: Standard deviation across contributing sources, in metres. This is the
            disagreement between sources, not a calibrated uncertainty; P6b checks
            whether it behaves like one.
        n_src: Number of sources that produced a finite height.
    """

    h_ens: np.ndarray
    h_sd: np.ndarray
    n_src: np.ndarray


def ensemble(
    df: pd.DataFrame, cols: list[str], weights: dict[str, float] | None = None
) -> EnsembleResult:
    """Combine per-source heights into one height per building.

    Args:
        df: Table with one column per source height.
        cols: Source columns to combine, in a fixed order.
        weights: Optional per-source weights (ensemble v2, fitted on the **tune** split
            as inverse MAE). When omitted, the unweighted median is used — robust to a
            single badly wrong source, which is the expected failure mode in the medina.

    Returns:
        An :class:`EnsembleResult`. Buildings with no finite source get NaN and
        ``n_src = 0`` rather than being dropped, so completeness stays measurable.

    Raises:
        KeyError: if a requested column is absent.
        ValueError: if a weight is negative.
    """
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise KeyError(f"ensemble columns not in the table: {missing}")

    values = df[cols].to_numpy(dtype=float)
    finite = np.isfinite(values)
    n_src = finite.sum(axis=1)

    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        # A building with no finite source is a legitimate, recorded outcome
        # (n_src == 0), not something to warn about on every run.
        warnings.filterwarnings("ignore", "All-NaN slice encountered", RuntimeWarning)
        warnings.filterwarnings("ignore", "Degrees of freedom <= 0", RuntimeWarning)
        warnings.filterwarnings("ignore", "Mean of empty slice", RuntimeWarning)
        if weights is None:
            h = np.nanmedian(np.where(finite, values, np.nan), axis=1)
        else:
            if any(weights.get(c, 0.0) < 0 for c in cols):
                raise ValueError("ensemble weights must be non-negative")
            w = np.array([weights.get(c, 0.0) for c in cols], dtype=float)[None, :] * finite
            total = w.sum(axis=1)
            h = np.where(
                total > 0,
                np.nansum(np.where(finite, values, 0.0) * w, axis=1)
                / np.where(total > 0, total, 1.0),
                np.nan,
            )
        # ddof=0 across the sources that exist; a single source has no spread to report.
        sd = np.where(n_src > 1, np.nanstd(np.where(finite, values, np.nan), axis=1), np.nan)

    return EnsembleResult(h_ens=h, h_sd=sd, n_src=n_src)


def render_height_maplibre(
    z_roof: np.ndarray, z_ground_centroid: np.ndarray, min_h: float = 2.5
) -> np.ndarray:
    """Height to hand MapLibre so its extrusion top lands on the true roof.

    With terrain enabled and ``fill-extrusion-base: 0``, MapLibre places the top of an
    extrusion at ``terrain(centroid) + height`` and its bottom 10 m below
    ``terrain(centroid)``. So the height passed to the renderer must be measured from
    terrain at the centroid — and from the *same* DEM that generated the terrain tiles,
    or the model floats.

    Negative bases are never passed: MapLibre clamps them to 0, which would silently
    discard the correction (ADR-0005).

    Args:
        z_roof: Absolute roof elevation, in metres.
        z_ground_centroid: Terrain elevation at the footprint centroid, in metres, same
            datum and same DEM as the terrain tiles.
        min_h: Floor applied so degenerate buildings stay visible, in metres.

    Returns:
        Render heights in metres; NaN propagates rather than becoming *min_h*, so a
        missing height shows up as a missing building rather than a 2.5 m stump.
    """
    z_roof = np.asarray(z_roof, dtype=float)
    z_ground = np.asarray(z_ground_centroid, dtype=float)
    h = z_roof - z_ground
    return np.where(np.isfinite(h), np.maximum(h, min_h), np.nan)
