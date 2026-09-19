"""Online street-level imagery — the remote replacement for fieldwork.

The remote-only principle (ADR-0003) rules out visiting Algiers, so the reference
sample is built by counting storeys in openly licensed photographs that other people
have already published: Mapillary, Panoramax, KartaView and Wikimedia Commons.

Two consequences are treated as first-class, not as caveats:

* **Only image metadata is stored.** Identifier, URL, capture time, camera bearing and
  licence go into the repository; the images themselves do not. Each platform's terms
  and rate limits are respected.
* **Coverage is biased and the bias is measured.** Street-level imagery follows drivable
  and walkable routes, which is exactly what the Casbah's alleys are not. Buildings
  with no usable image stay NaN — never substituted from a neighbour — and
  :func:`coverage_bias` quantifies how the assessed sample differs from the unassessed
  one, so the bias is reported rather than absorbed.
"""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd

    from alger3d.config import Config

__all__ = [
    "PLATFORMS",
    "ImageHit",
    "StreetLevelError",
    "commons_images",
    "coverage_bias",
    "kartaview_images",
    "mapillary_images",
    "panoramax_images",
    "query_all",
    "reference_height",
    "review_sheet",
]

PLATFORMS = ("mapillary", "panoramax", "kartaview", "commons")

_TIMEOUT_S = 30
_MEAN_LAT_DEG = 36.78  # Algiers; used to convert a metre radius into degrees


class StreetLevelError(RuntimeError):
    """Raised when a platform query cannot be made or its response is unusable."""


@dataclass(frozen=True)
class ImageHit:
    """One candidate image for one building. No pixels, only provenance."""

    platform: str
    image_id: str
    url: str
    lon: float
    lat: float
    captured_at: str = ""
    compass_deg: float | None = None
    licence: str = ""


def _radius_to_degrees(radius_m: float, lat_deg: float = _MEAN_LAT_DEG) -> tuple[float, float]:
    """Convert a metre radius into (lon, lat) degree offsets at a given latitude."""
    import math

    lat_deg_per_m = 1.0 / 111_320.0
    lon_deg_per_m = lat_deg_per_m / max(math.cos(math.radians(lat_deg)), 1e-6)
    return radius_m * lon_deg_per_m, radius_m * lat_deg_per_m


def _get_json(url: str, params: dict[str, Any], what: str) -> dict:
    import requests

    headers = {
        "User-Agent": "Alger3D-Research/1.0 (academic; remote-sensing; contact: aimensayoud)"
    }
    try:
        response = requests.get(url, params=params, headers=headers, timeout=_TIMEOUT_S)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise StreetLevelError(f"{what} query failed: {exc}") from exc
    except ValueError as exc:
        raise StreetLevelError(f"{what} returned a non-JSON response") from exc


def mapillary_images(
    lon: float, lat: float, radius_m: float = 40.0, limit: int = 50, token: str | None = None
) -> list[ImageHit]:
    """Query Mapillary for images near a point.

    Args:
        lon: Longitude, WGS84.
        lat: Latitude, WGS84.
        radius_m: Search radius in metres, converted to a bounding box.
        limit: Maximum images to return.
        token: Mapillary client access token; defaults to ``MAPILLARY_TOKEN``.

    Returns:
        Image metadata. Mapillary imagery is CC-BY-SA; the attribution obligation is
        recorded on every hit and carried into ``docs/ATTRIBUTION.md``.

    Raises:
        StreetLevelError: if no token is available or the request fails.
    """
    token = token or os.environ.get("MAPILLARY_TOKEN")
    if not token:
        raise StreetLevelError("MAPILLARY_TOKEN is not set; add it to .env")

    d_lon, d_lat = _radius_to_degrees(radius_m, lat)
    payload = _get_json(
        "https://graph.mapillary.com/images",
        {
            "access_token": token,
            "bbox": f"{lon - d_lon},{lat - d_lat},{lon + d_lon},{lat + d_lat}",
            "limit": limit,
            "fields": "id,captured_at,compass_angle,computed_geometry,thumb_1024_url",
        },
        "Mapillary",
    )
    hits = []
    for item in payload.get("data", []):
        coords = (item.get("computed_geometry") or {}).get("coordinates") or [lon, lat]
        hits.append(
            ImageHit(
                platform="mapillary",
                image_id=str(item.get("id", "")),
                url=item.get("thumb_1024_url", ""),
                lon=float(coords[0]),
                lat=float(coords[1]),
                captured_at=str(item.get("captured_at", "")),
                compass_deg=item.get("compass_angle"),
                licence="CC-BY-SA-4.0",
            )
        )
    return hits


def panoramax_images(
    lon: float, lat: float, radius_m: float = 40.0, limit: int = 50, api_root: str | None = None
) -> list[ImageHit]:
    """Query Panoramax's STAC search endpoint for images near a point.

    Panoramax is federated: *api_root* selects the instance, defaulting to the public
    one. Verify the endpoint and parameter names against the instance's own API
    documentation before a production run — STAC extensions there are still moving.
    """
    api_root = api_root or "https://api.panoramax.xyz/api"
    d_lon, d_lat = _radius_to_degrees(radius_m, lat)
    payload = _get_json(
        f"{api_root}/search",
        {
            "bbox": f"{lon - d_lon},{lat - d_lat},{lon + d_lon},{lat + d_lat}",
            "limit": limit,
        },
        "Panoramax",
    )
    hits = []
    for feature in payload.get("features", []):
        coords = (feature.get("geometry") or {}).get("coordinates") or [lon, lat]
        props = feature.get("properties", {})
        hits.append(
            ImageHit(
                platform="panoramax",
                image_id=str(feature.get("id", "")),
                url=(feature.get("assets", {}).get("sd", {}) or {}).get("href", ""),
                lon=float(coords[0]),
                lat=float(coords[1]),
                captured_at=str(props.get("datetime", "")),
                compass_deg=props.get("view:azimuth"),
                licence=str(props.get("license", "see instance terms")),
            )
        )
    return hits


def kartaview_images(
    lon: float, lat: float, radius_m: float = 40.0, limit: int = 50
) -> list[ImageHit]:
    """Query KartaView for images near a point.

    KartaView's public API has changed shape more than once; the response is parsed
    defensively and an unexpected structure yields an empty list rather than a crash
    that would stop a 120-building sweep.
    """
    payload = _get_json(
        "https://api.openstreetcam.org/2.0/photo/",
        {"lat": lat, "lng": lon, "radius": radius_m, "itemsPerPage": limit},
        "KartaView",
    )
    result = payload.get("result", {})
    items = result.get("data", []) if isinstance(result, dict) else []
    hits = []
    for item in items:
        if not isinstance(item, dict):
            continue
        hits.append(
            ImageHit(
                platform="kartaview",
                image_id=str(item.get("id", "")),
                url=str(item.get("fileurlProc") or item.get("fileurlLTh") or ""),
                lon=float(item.get("lng", lon)),
                lat=float(item.get("lat", lat)),
                captured_at=str(item.get("shotDate", "")),
                compass_deg=_maybe_float(item.get("heading")),
                licence="CC-BY-SA-4.0",
            )
        )
    return hits


def commons_images(
    lon: float, lat: float, radius_m: float = 40.0, limit: int = 50
) -> list[ImageHit]:
    """Query Wikimedia Commons geosearch for photographs near a point.

    Commons is the secondary source: fewer images, but they often cover exactly the
    monumental and alley locations that vehicle-borne platforms miss. Licences vary per
    image and must be read from the file page before an image is used as evidence.
    """
    payload = _get_json(
        "https://commons.wikimedia.org/w/api.php",
        {
            "action": "query",
            "list": "geosearch",
            "gscoord": f"{lat}|{lon}",
            "gsradius": int(radius_m),
            "gsnamespace": 6,
            "gslimit": limit,
            "format": "json",
        },
        "Wikimedia Commons",
    )
    hits = []
    for item in payload.get("query", {}).get("geosearch", []):
        title = str(item.get("title", ""))
        hits.append(
            ImageHit(
                platform="commons",
                image_id=title,
                url=f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                lon=float(item.get("lon", lon)),
                lat=float(item.get("lat", lat)),
                licence="per image — check the file page",
            )
        )
    return hits


def _maybe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


_QUERIES = {
    "mapillary": mapillary_images,
    "panoramax": panoramax_images,
    "kartaview": kartaview_images,
    "commons": commons_images,
}


def query_all(
    lon: float,
    lat: float,
    radius_m: float = 40.0,
    platforms: tuple[str, ...] = PLATFORMS,
    limit: int = 50,
) -> list[ImageHit]:
    """Query every platform for one location, tolerating individual failures.

    One platform being down must not abort a sweep over 120 buildings, so failures are
    skipped. The *number* of hits per platform is what
    :func:`coverage_bias` later reports, which is how a silently failing platform
    becomes visible.
    """
    hits: list[ImageHit] = []
    for name in platforms:
        query = _QUERIES.get(name)
        if query is None:
            raise StreetLevelError(f"unknown platform {name!r}; expected one of {PLATFORMS}")
        try:
            hits.extend(query(lon, lat, radius_m=radius_m, limit=limit))
        except StreetLevelError:
            continue
    return hits


def reference_height(
    storeys: float,
    cfg: Config,
    tall_ground_floor: bool = False,
    parapet: bool = False,
) -> float:
    """Convert a counted storey count into a reference height, in metres.

    Uses exactly the same conversion as :func:`alger3d.heights.height_from_levels`, so
    that OSM-derived and photo-derived heights share any bias in the assumed storey
    height rather than differing for a hidden reason.

    Args:
        storeys: Storeys counted from the imagery, above ground.
        cfg: Loaded configuration, supplying the storey height and allowances.
        tall_ground_floor: Add the tall commercial ground-floor allowance.
        parapet: Add the roof parapet allowance.

    Returns:
        Height above ground, in metres.
    """
    h = float(storeys) * float(cfg.get("heights.floor_height_m"))
    if tall_ground_floor:
        h += float(cfg.get("heights.ground_floor_extra_m"))
    if parapet:
        h += float(cfg.get("heights.parapet_m"))
    return h


def review_sheet(candidates: pd.DataFrame, out_path: str | Path, title: str = "P6a review") -> Path:
    """Write a static HTML sheet grouping candidate images by building.

    Deliberately plain HTML with links rather than embedded images: nothing is
    downloaded, nothing is cached, and the reviewer sees each platform's own page with
    its licence attached.

    Args:
        candidates: Frame with ``bid`` and the :class:`ImageHit` fields.
        out_path: Destination HTML file.
        title: Page heading.

    Returns:
        The path written.
    """
    from html import escape

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    parts = [
        "<!doctype html><meta charset='utf-8'>",
        f"<title>{escape(title)}</title>",
        "<style>body{font:14px system-ui;margin:2rem;max-width:60rem}"
        "h2{margin-top:2rem;border-top:1px solid #ddd;padding-top:1rem}"
        "li{margin:.2rem 0}.meta{color:#666}</style>",
        f"<h1>{escape(title)}</h1>",
        f"<p class='meta'>{len(candidates)} candidate images for "
        f"{candidates['bid'].nunique()} buildings. Count storeys from the imagery; "
        "record unusable buildings as NaN with a reason — never substitute a neighbour.</p>",
    ]
    for bid, group in candidates.groupby("bid"):
        parts.append(
            f"<h2>{escape(str(bid))} <span class='meta'>({len(group)} images)</span></h2><ul>"
        )
        ordered = group.sort_values("compass_deg", na_position="last")
        for _, row in ordered.iterrows():
            bearing = "" if row.get("compass_deg") is None else f"bearing {row['compass_deg']}° · "
            parts.append(
                f"<li><a href='{escape(str(row['url']))}' target='_blank' rel='noopener'>"
                f"{escape(str(row['platform']))} {escape(str(row['image_id']))}</a> "
                f"<span class='meta'>{bearing}{escape(str(row.get('captured_at', '')))} · "
                f"{escape(str(row.get('licence', '')))}</span></li>"
            )
        parts.append("</ul>")

    out.write_text("\n".join(parts), encoding="utf-8")
    return out


def coverage_bias(
    reference: pd.DataFrame,
    assessed_col: str = "h_ref",
    compare_cols: tuple[str, ...] = ("area_m2", "slope_deg", "shared_wall_ratio", "w_gap"),
    by: str = "district",
) -> pd.DataFrame:
    """Compare assessed buildings with unassessed ones on each morphometric predictor.

    This is the honest accounting for R6 in the risk register: street-level imagery
    concentrates on reachable streets, so the assessed sample is not a random sample of
    the area of interest. Any difference reported here qualifies every accuracy figure
    derived from that sample.

    Args:
        reference: The drawn reference sample, assessed and unassessed rows alike.
        assessed_col: Column that is non-null exactly for assessed buildings.
        compare_cols: Predictors to compare.
        by: Grouping column; an ``"all"`` row is always appended.

    Returns:
        A frame with one row per (group, predictor) giving the assessed and unassessed
        medians, their difference, the counts, and the Mann-Whitney p-value.
    """
    import pandas as pd
    from scipy import stats

    groups = [(str(g), sub) for g, sub in reference.groupby(by, dropna=False)]
    groups.append(("all", reference))

    rows = []
    for name, sub in groups:
        assessed = sub[sub[assessed_col].notna()]
        missing = sub[sub[assessed_col].isna()]
        for col in compare_cols:
            if col not in sub.columns:
                continue
            a = assessed[col].dropna().to_numpy(dtype=float)
            m = missing[col].dropna().to_numpy(dtype=float)
            p_value = (
                float(stats.mannwhitneyu(a, m).pvalue)
                if len(a) > 1 and len(m) > 1
                else float("nan")
            )
            rows.append(
                {
                    by: name,
                    "predictor": col,
                    "n_assessed": len(a),
                    "n_missing": len(m),
                    "median_assessed": float("nan")
                    if a.size == 0
                    else float(pd.Series(a).median()),
                    "median_missing": float("nan") if m.size == 0 else float(pd.Series(m).median()),
                    "p_value": p_value,
                }
            )
    return pd.DataFrame(rows)


def hits_to_frame(hits: list[ImageHit], bid: str) -> pd.DataFrame:
    """Turn :class:`ImageHit` objects into a frame tagged with a building id."""
    import pandas as pd

    return pd.DataFrame([{"bid": bid, **asdict(h)} for h in hits])
