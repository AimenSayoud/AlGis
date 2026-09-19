"""ICESat-2 spaceborne LiDAR as an independent height reference.

ATL03 photons and ATL08 classifications give a sparse but unbiased check on both roof
elevations and the terrain model itself. Sparse is the operative word: only a handful
of ground tracks cross a 2 km² area of interest, so this validates the *other*
references rather than replacing them.

ICESat-2 heights are **ellipsoidal** (WGS84). They are converted to EGM2008 explicitly
via :func:`alger3d.crs.ell_to_egm08`, which raises if PROJ lacks the geoid grid. Over
Algiers the separation is around 40 m, so an unconverted comparison would not look
subtly wrong — it would look catastrophically wrong, which is the point of converting
loudly.

Search and download need NASA Earthdata credentials and are marked as such; every
function that computes something works offline on an already-downloaded granule.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from alger3d.crs import ell_to_egm08

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd
    import pandas as pd

    from alger3d.config import Config

__all__ = [
    "ATL03_BEAMS",
    "PhotonTable",
    "download_granules",
    "ground_photons_near",
    "photons_to_egm08",
    "read_atl03",
    "roof_elevations",
    "search_granules",
]

#: The six ATL03/ATL08 beam groups; strong beams carry most usable urban returns.
ATL03_BEAMS = ("gt1l", "gt1r", "gt2l", "gt2r", "gt3l", "gt3r")

PhotonTable = "pd.DataFrame"


def search_granules(cfg: Config, products: tuple[str, ...] | None = None) -> list[Any]:
    """Find ICESat-2 granules crossing the area of interest.

    Requires NASA Earthdata credentials in the environment (``EARTHDATA_USERNAME`` and
    ``EARTHDATA_PASSWORD``); ``earthaccess.login(strategy="environment")`` is called by
    the caller, not here, so that a notebook logs in once.

    Args:
        cfg: Loaded configuration.
        products: Product short names; defaults to ``sources.icesat2.products``.

    Returns:
        The granule metadata objects returned by ``earthaccess``.
    """
    import earthaccess

    from alger3d.aoi import bbox_wgs84

    products = products or tuple(cfg.get("sources.icesat2.products"))
    bbox = bbox_wgs84(cfg)
    results: list[Any] = []
    for product in products:
        results.extend(
            earthaccess.search_data(
                short_name=product,
                bounding_box=bbox,
                temporal=(cfg.get("sources.icesat2.start"), None),
            )
        )
    return results


def download_granules(cfg: Config, granules: list[Any]) -> list[Path]:
    """Download granules into ``data/00_raw/icesat2/`` and return their paths.

    The caller registers each file in the manifest; this function deliberately does not,
    so that a partial download cannot leave provenance claiming more than was fetched.
    """
    import earthaccess

    target = cfg.path("raw", "icesat2")
    target.mkdir(parents=True, exist_ok=True)
    return [Path(p) for p in earthaccess.download(granules, str(target))]


def read_atl03(
    path: str | Path,
    beams: tuple[str, ...] = ATL03_BEAMS,
    min_confidence: int = 4,
    surface_type_index: int = 1,
) -> pd.DataFrame:
    """Read ATL03 photon heights, keeping only high-confidence returns.

    Args:
        path: ATL03 HDF5 granule.
        beams: Beam groups to read.
        min_confidence: Minimum ``signal_conf_ph`` value; 4 is the high-confidence class.
        surface_type_index: Column of ``signal_conf_ph`` to use. Index 1 is land.

    Returns:
        A frame with ``beam``, ``lon``, ``lat``, ``h_ell`` (metres, WGS84 ellipsoidal)
        and ``confidence``. The ``_ell`` suffix is load-bearing: nothing downstream may
        treat this column as an orthometric height.
    """
    import h5py
    import pandas as pd

    frames = []
    with h5py.File(path, "r") as f:
        for beam in beams:
            if beam not in f:
                continue
            group = f[beam]["heights"]
            conf = np.asarray(group["signal_conf_ph"])
            conf = conf[:, surface_type_index] if conf.ndim == 2 else conf
            keep = conf >= min_confidence
            if not keep.any():
                continue
            frames.append(
                pd.DataFrame(
                    {
                        "beam": beam,
                        "lon": np.asarray(group["lon_ph"])[keep],
                        "lat": np.asarray(group["lat_ph"])[keep],
                        "h_ell": np.asarray(group["h_ph"])[keep],
                        "confidence": conf[keep],
                    }
                )
            )
    return (
        pd.concat(frames, ignore_index=True)
        if frames
        else pd.DataFrame(columns=["beam", "lon", "lat", "h_ell", "confidence"])
    )


def photons_to_egm08(df: pd.DataFrame, ell_col: str = "h_ell", out_col: str = "z") -> pd.DataFrame:
    """Convert ellipsoidal photon heights to EGM2008 orthometric elevations.

    Args:
        df: Frame with ``lon``, ``lat`` and an ellipsoidal height column.
        ell_col: Name of the ellipsoidal height column; must end in ``_ell``.
        out_col: Name for the orthometric column.

    Returns:
        A copy of *df* with the orthometric column added.

    Raises:
        ValueError: if *ell_col* does not carry the ``_ell`` suffix — the suffix is how
            the codebase keeps the two datums apart, so an unmarked column is refused.
        alger3d.crs.GeoidGridMissingError: if PROJ has no EGM2008 grid.
    """
    from alger3d.crs import ELLIPSOIDAL_SUFFIX

    if not ell_col.endswith(ELLIPSOIDAL_SUFFIX):
        raise ValueError(
            f"{ell_col!r} does not end in {ELLIPSOIDAL_SUFFIX!r}; refusing to convert a "
            "column whose datum is not declared by its name"
        )
    out = df.copy()
    out[out_col] = ell_to_egm08(
        df["lon"].to_numpy(dtype=float),
        df["lat"].to_numpy(dtype=float),
        df[ell_col].to_numpy(dtype=float),
    )
    return out


def roof_elevations(
    photons: gpd.GeoDataFrame,
    cores: gpd.GeoDataFrame,
    id_col: str = "bid",
    z_col: str = "z",
    quantile: float = 0.9,
    min_photons: int = 3,
) -> pd.DataFrame:
    """Roof elevation per building from photons falling inside its eroded core.

    A high quantile rather than the maximum: single photons sit on aerials, water tanks
    and noise, and the maximum would chase them.

    Args:
        photons: Point layer with orthometric elevations, in the cores' CRS.
        cores: Eroded footprints from :func:`alger3d.heights.robust_core`.
        id_col: Building identifier column present on *cores*.
        z_col: Orthometric elevation column on *photons*.
        quantile: Quantile of photon elevations taken as the roof.
        min_photons: Buildings with fewer photons are reported with NaN, not guessed.

    Returns:
        A frame with *id_col*, ``z_roof_is2`` (metres, EGM2008) and ``n_photons``.
    """
    import geopandas as gpd
    import pandas as pd

    joined = gpd.sjoin(
        photons[[z_col, "geometry"]], cores[[id_col, "geometry"]], how="inner", predicate="within"
    )
    if joined.empty:
        return pd.DataFrame(columns=[id_col, "z_roof_is2", "n_photons"])

    grouped = joined.groupby(id_col)[z_col]
    out = pd.DataFrame(
        {
            "z_roof_is2": grouped.quantile(quantile),
            "n_photons": grouped.size(),
        }
    ).reset_index()
    out.loc[out["n_photons"] < min_photons, "z_roof_is2"] = np.nan
    return out


def ground_photons_near(
    photons: gpd.GeoDataFrame,
    buildings: gpd.GeoDataFrame,
    max_distance_m: float = 20.0,
) -> gpd.GeoDataFrame:
    """Select photons on open ground near, but not on, buildings.

    These are the ones that test the terrain model itself — the component of the error
    budget that a roof-only comparison cannot separate from building-height error.

    Args:
        photons: Point layer in a metric CRS.
        buildings: Footprints in the same CRS.
        max_distance_m: Keep photons within this distance of any building.

    Returns:
        The subset of *photons* outside every footprint but within *max_distance_m*
        of one.
    """
    import geopandas as gpd

    inside = gpd.sjoin(photons, buildings[["geometry"]], how="inner", predicate="within").index
    outside = photons.loc[~photons.index.isin(inside)]
    near = gpd.sjoin_nearest(
        outside, buildings[["geometry"]], how="inner", max_distance=max_distance_m
    )
    return outside.loc[near.index.unique()]
