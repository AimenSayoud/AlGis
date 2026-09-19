"""Area of interest and district strata.

The AOI is frozen at the end of phase P0 (ADR-0002). Everything downstream derives its
extent from here, so that changing the study area is a single, deliberate, documented
act rather than a drift in bounding boxes scattered across notebooks.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from alger3d.crs import assert_crs

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd

    from alger3d.config import Config

__all__ = [
    "AOIError",
    "aoi_area_km2",
    "aoi_buffered",
    "assign_districts",
    "bbox_wgs84",
    "load_aoi",
    "load_districts",
    "validate_aoi",
]


class AOIError(RuntimeError):
    """Raised when the area of interest is missing, multi-part or out of bounds."""


def load_aoi(cfg: Config, crs: str | None = None) -> gpd.GeoDataFrame:
    """Load the frozen AOI polygon.

    Args:
        cfg: Loaded configuration.
        crs: Target CRS. Defaults to the metric working CRS.

    Raises:
        AOIError: if the file has not been created yet (phase P0).
    """
    import geopandas as gpd

    path = cfg.root / cfg.get("aoi.file")
    if not path.exists():
        raise AOIError(
            f"AOI not found at {path}. Draw it in P0 over OSM and Sentinel-2, then freeze "
            "it (see docs/decisions/0002-area-of-interest.md)."
        )
    gdf = gpd.read_file(path)
    if gdf.crs is None:
        raise AOIError(f"{path} declares no CRS")
    return gdf.to_crs(crs or cfg.work_crs)


def load_districts(cfg: Config, crs: str | None = None) -> gpd.GeoDataFrame:
    """Load the district strata (Bab El Oued, Casbah, Telemly).

    Raises:
        AOIError: if the file is missing or lacks the configured district column.
    """
    import geopandas as gpd

    path = cfg.root / cfg.get("aoi.districts")
    if not path.exists():
        raise AOIError(f"district strata not found at {path} (created in P0)")
    gdf = gpd.read_file(path).to_crs(crs or cfg.work_crs)
    column = cfg.get("aoi.district_column")
    if column not in gdf.columns:
        raise AOIError(f"{path} has no {column!r} column; found {list(gdf.columns)}")
    return gdf


def aoi_buffered(cfg: Config, buffer_m: float | None = None) -> gpd.GeoDataFrame:
    """Return the AOI buffered by the configured processing margin.

    The buffer exists so that edge buildings see their neighbours when morphometrics
    are computed; results are reported for the unbuffered AOI only.
    """
    buffer_m = cfg.get("aoi.buffer_m") if buffer_m is None else buffer_m
    gdf = load_aoi(cfg)
    out = gdf.copy()
    out["geometry"] = gdf.geometry.buffer(buffer_m)
    return out


def bbox_wgs84(cfg: Config, buffered: bool = True) -> tuple[float, float, float, float]:
    """Return ``(west, south, east, north)`` in EPSG:4326 for data downloads."""
    gdf = aoi_buffered(cfg) if buffered else load_aoi(cfg)
    west, south, east, north = gdf.to_crs(cfg.geo_crs).total_bounds
    return float(west), float(south), float(east), float(north)


def aoi_area_km2(cfg: Config) -> float:
    """Return the AOI area in square kilometres, measured in the metric working CRS."""
    return float(load_aoi(cfg).area.sum() / 1e6)


def assign_districts(
    gdf: gpd.GeoDataFrame, districts: gpd.GeoDataFrame, column: str = "district"
) -> gpd.GeoDataFrame:
    """Label each feature with the district containing its representative point.

    Centroids are avoided in favour of ``representative_point`` because a concave
    Casbah block's centroid can fall outside the polygon and land in the wrong stratum.

    Returns:
        A copy of *gdf* with the district column added; features outside every
        district get a null label.
    """
    import geopandas as gpd

    assert_crs(gdf, str(districts.crs), "features being assigned to districts")
    points = gdf.copy()
    points["geometry"] = gdf.geometry.representative_point()
    joined = gpd.sjoin(
        points[["geometry"]],
        districts[[column, "geometry"]],
        how="left",
        predicate="within",
    )
    # sjoin can emit several rows when districts overlap; keep the first deterministically.
    labels = joined[~joined.index.duplicated(keep="first")][column]
    out = gdf.copy()
    out[column] = labels.reindex(gdf.index).to_numpy()
    return out


def validate_aoi(cfg: Config) -> dict[str, float]:
    """Check the AOI against the sanity bounds in the configuration.

    Verifies that the AOI is a single valid polygon of the expected size and that the
    districts tile it (symmetric difference under 1 % of the AOI area).

    Returns:
        ``{"area_km2": ..., "n_parts": ..., "district_symdiff_share": ...}``.

    Raises:
        AOIError: on any violation.
    """
    gdf = load_aoi(cfg)
    if len(gdf) != 1:
        raise AOIError(f"AOI must be a single feature, found {len(gdf)}")
    geom = gdf.geometry.iloc[0]
    if not geom.is_valid:
        raise AOIError("AOI geometry is invalid; repair it before freezing")

    area_km2 = geom.area / 1e6
    lo = cfg.get("aoi.min_area_km2")
    hi = cfg.get("aoi.max_area_km2")
    if not lo <= area_km2 <= hi:
        raise AOIError(f"AOI area {area_km2:.2f} km² outside the planned range [{lo}, {hi}] km²")

    districts = load_districts(cfg)
    union = districts.geometry.union_all()
    symdiff = geom.symmetric_difference(union).area / geom.area
    if symdiff > 0.01:
        raise AOIError(
            f"districts differ from the AOI by {symdiff:.1%} of its area (limit 1 %); "
            "every building must belong to exactly one stratum"
        )
    n_parts = 1 if geom.geom_type == "Polygon" else len(geom.geoms)
    return {
        "area_km2": float(area_km2),
        "n_parts": float(n_parts),
        "district_symdiff_share": float(symdiff),
    }
