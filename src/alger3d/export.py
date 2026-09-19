"""Model exports, with licence variants enforced structurally.

The project publishes two variants of every output:

* ``_open`` — derived only from open-licensed inputs (ODbL, CC-BY, Copernicus);
* ``_research`` — may additionally include CC-BY-NC-SA inputs (FABDEM) and
  provider-restricted VHR-derived values.

Licence leakage is risk R4, and the mitigation here is not a convention people
remember: :func:`check_variant` inspects which source columns a table actually carries
and **refuses** to write an ``_open`` file that contains a restricted source. The
operator cannot forget.

CityJSON is the authoritative geometry, carrying absolute ``z_base`` and ``z_roof``.
GeoJSON/PMTiles carry ``render_h``, which exists only so that a renderer agrees with
the authoritative model (ADR-0005).
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover
    import geopandas as gpd

    from alger3d.config import Config

__all__ = [
    "SOURCE_LICENCE_CLASS",
    "ExportError",
    "check_variant",
    "to_cityjson",
    "to_geojson",
    "to_pmtiles",
    "variant_path",
    "web_attributes",
]

#: Which licence class each height column inherits from its input.
SOURCE_LICENCE_CLASS = {
    "h_ob25d": "open",
    "h_gba": "open",
    "h_gba_attr": "open",
    "h_osm": "open",
    "h_ref": "open",
    "h_glo_nd": "noncommercial",  # GLO-30 minus FABDEM: FABDEM is CC-BY-NC-SA
    "h_vhr": "restricted",
    "z_base": "noncommercial",  # derived from the research DTM by default
    "z_roof": "noncommercial",
}

#: Attributes carried into the web tiles. Deliberately short: tiles are not an archive.
WEB_ATTRIBUTES = (
    "bid",
    "district",
    "h_ens",
    "h_sd",
    "n_src",
    "render_h",
    "flag_basement_exceeded",
    "flag_merged_block",
)


class ExportError(RuntimeError):
    """Raised when an export would violate a licence variant or lose its datum."""


def variant_path(cfg: Config, section: str, stem: str, suffix: str, variant: str) -> Path:
    """Build an output path carrying its variant, e.g. ``buildings_open.geojson``."""
    spec = cfg.variant(variant)
    return cfg.path(section, f"{stem}{spec.suffix}{suffix}")


def check_variant(
    gdf: gpd.GeoDataFrame,
    cfg: Config,
    variant: str,
    licence_map: dict[str, str] | None = None,
) -> list[str]:
    """Verify that a table may be published under *variant*.

    Args:
        gdf: Table about to be written.
        cfg: Loaded configuration.
        variant: Variant name, ``"open"`` or ``"research"``.
        licence_map: Column to licence-class mapping; defaults to
            :data:`SOURCE_LICENCE_CLASS`.

    Returns:
        The columns that were checked and are permitted.

    Raises:
        ExportError: naming every offending column and its licence class. Drop those
            columns, or publish under the ``research`` variant.
    """
    spec = cfg.variant(variant)
    licence_map = licence_map or SOURCE_LICENCE_CLASS

    offenders = {
        col: cls for col, cls in licence_map.items() if col in gdf.columns and not spec.allows(cls)
    }
    if offenders:
        listing = ", ".join(f"{c} ({cls})" for c, cls in sorted(offenders.items()))
        raise ExportError(
            f"variant {variant!r} permits {spec.allowed_licence_classes} but the table "
            f"carries {listing}. Drop these columns or export the research variant."
        )
    return [c for c in licence_map if c in gdf.columns]


def web_attributes(
    gdf: gpd.GeoDataFrame, attributes: tuple[str, ...] = WEB_ATTRIBUTES
) -> gpd.GeoDataFrame:
    """Reduce a building table to the attributes the viewer needs.

    Raises:
        ExportError: if ``render_h`` is absent. A viewer layer without it would be
            extruded from raw ``h_ens``, which floats every building on a slope.
    """
    if "render_h" not in gdf.columns:
        raise ExportError(
            "render_h is missing; MapLibre needs a height relative to terrain at the "
            "centroid (see alger3d.heights.render_height_maplibre)"
        )
    keep = [c for c in attributes if c in gdf.columns]
    return gdf[[*keep, "geometry"]].copy()


def to_geojson(gdf: gpd.GeoDataFrame, path: str | Path, cfg: Config) -> Path:
    """Write a GeoJSON layer in EPSG:4326 for tiling.

    Raises:
        ExportError: if the layer has no CRS.
    """
    if gdf.crs is None:
        raise ExportError("refusing to write GeoJSON from a layer with no CRS")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    gdf.to_crs(cfg.geo_crs).to_file(out, driver="GeoJSON")
    return out


def to_pmtiles(
    geojson: str | Path,
    path: str | Path,
    layer: str = "buildings",
    min_zoom: int = 13,
    max_zoom: int = 17,
) -> Path:
    """Tile a GeoJSON layer with tippecanoe.

    Args:
        geojson: Source GeoJSON.
        path: Destination ``.pmtiles``.
        layer: Layer name referenced by the MapLibre style.
        min_zoom: Minimum zoom; below this the extrusions are not legible anyway.
        max_zoom: Maximum zoom.

    Returns:
        The path written.

    Raises:
        ExportError: if tippecanoe is not installed or exits non-zero.
    """
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "tippecanoe",
        "-o",
        str(out),
        "-l",
        layer,
        "-Z",
        str(min_zoom),
        "-z",
        str(max_zoom),
        "--drop-densest-as-needed",
        "--force",
        str(geojson),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except FileNotFoundError as exc:
        raise ExportError(
            "tippecanoe is not installed; `conda install -c conda-forge tippecanoe`"
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise ExportError(f"tippecanoe failed: {exc.stderr.strip()}") from exc
    return out


def _prism(
    footprint, z_base: float, z_roof: float
) -> tuple[list[list[float]], list[list[list[int]]]]:
    """Build an LoD1 solid: vertices and boundary indices with Ground/Wall/Roof order."""
    exterior = list(footprint.exterior.coords)[:-1]  # drop the repeated closing vertex
    n = len(exterior)
    vertices = [[x, y, z_base] for x, y in exterior] + [[x, y, z_roof] for x, y in exterior]

    ground = [list(range(n - 1, -1, -1))]  # clockwise seen from above: outward normal down
    roof = [list(range(n, 2 * n))]
    walls = [[[i, (i + 1) % n, n + (i + 1) % n, n + i]] for i in range(n)]
    return vertices, [ground, *walls, roof]


def to_cityjson(
    gdf: gpd.GeoDataFrame,
    path: str | Path,
    cfg: Config,
    z_base_col: str = "z_base",
    z_roof_col: str = "z_roof",
    id_col: str = "bid",
    attributes: tuple[str, ...] = (),
) -> Path:
    """Write the authoritative LoD1 model as CityJSON.

    Geometry is absolute: every solid runs from ``z_base`` to ``z_roof`` in EGM2008, in
    the metric working CRS. This is the deliverable that stays correct for buildings
    whose terrain drop exceeds MapLibre's basement — those render imperfectly but are
    modelled exactly.

    Args:
        gdf: Buildings with absolute base and roof elevations, in the working CRS.
        path: Destination ``.city.json``.
        cfg: Loaded configuration.
        z_base_col: Column holding absolute base elevation, in metres.
        z_roof_col: Column holding absolute roof elevation, in metres.
        id_col: Building identifier column.
        attributes: Extra columns to attach to each city object.

    Returns:
        The path written.

    Raises:
        ExportError: on a missing column, a non-metric CRS, or roofs below bases.
    """
    for col in (z_base_col, z_roof_col, id_col):
        if col not in gdf.columns:
            raise ExportError(f"CityJSON export needs a {col!r} column")

    from alger3d.crs import assert_crs

    assert_crs(gdf, cfg.work_crs, "CityJSON export")

    usable = gdf[gdf[z_base_col].notna() & gdf[z_roof_col].notna()].copy()
    inverted = int((usable[z_roof_col] < usable[z_base_col]).sum())
    if inverted:
        raise ExportError(f"{inverted} buildings have a roof below their base; fix P4/P5 first")

    vertices: list[list[float]] = []
    city_objects: dict[str, Any] = {}

    for _, row in usable.iterrows():
        geom = row.geometry
        polygons = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        boundaries: list[Any] = []
        for poly in polygons:
            local_vertices, faces = _prism(poly, float(row[z_base_col]), float(row[z_roof_col]))
            offset = len(vertices)
            vertices.extend(local_vertices)
            boundaries.extend([[[i + offset for i in ring] for ring in face] for face in faces])

        n_walls = len(boundaries) - 2 * len(polygons)
        surfaces = [{"type": "GroundSurface"}, {"type": "RoofSurface"}, {"type": "WallSurface"}]
        values = []
        for _poly in polygons:
            values.extend([0] + [2] * (n_walls // max(len(polygons), 1)) + [1])

        city_objects[str(row[id_col])] = {
            "type": "Building",
            "attributes": {a: _jsonable(row[a]) for a in attributes if a in usable.columns},
            "geometry": [
                {
                    "type": "Solid",
                    "lod": "1.0",
                    "boundaries": [boundaries],
                    "semantics": {"surfaces": surfaces, "values": [values]},
                }
            ],
        }

    document = {
        "type": "CityJSON",
        "version": "2.0",
        "metadata": {
            "referenceSystem": f"https://www.opengis.net/def/crs/EPSG/0/{cfg.work_crs.split(':')[-1]}",
            "title": "ALGER-3D LoD1 buildings",
            "identifier": "alger3d-lod1",
            "geographicalExtent": _extent(vertices),
        },
        "CityObjects": city_objects,
        "vertices": vertices,
        "transform": {"scale": [0.001, 0.001, 0.001], "translate": [0.0, 0.0, 0.0]},
    }
    # Vertices must be integers once a transform is declared.
    document["vertices"] = [[round(c / 0.001) for c in v] for v in vertices]

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document), encoding="utf-8")
    return out


def _extent(vertices: list[list[float]]) -> list[float]:
    if not vertices:
        return [0.0] * 6
    arr = np.asarray(vertices, dtype=float)
    return [*arr.min(axis=0).tolist(), *arr.max(axis=0).tolist()]


def _jsonable(value: Any) -> Any:
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value
