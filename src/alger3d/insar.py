"""Sentinel-1 line-of-sight geometry and ascending/descending decomposition.

The planning documents flag the sign convention as the trap here, and they are right:
a flipped east component turns subsidence on a west-facing slope into uplift without
anything looking wrong. This module therefore avoids inheriting a processor's angle
convention. It builds the line-of-sight vector from a quantity with an unambiguous
physical meaning — the **flight heading** and the **look side** — and
:func:`mintpy_azimuth_to_heading` converts MintPy's stored angle into that.

Convention, stated once and tested:

* The LOS unit vector points **from the ground target to the satellite**, in
  (east, north, up).
* A velocity is positive when the ground moves **towards** the satellite.
* Right-looking SAR (both Sentinel-1 geometries) sees targets to the right of its
  flight direction, so from the target the satellite lies at ``heading - 90°``.

The consequence, which the tests assert: an **ascending** pass (heading ≈ 347°) has a
**negative** east sensitivity, a **descending** pass (heading ≈ 193°) a **positive**
one. Their difference is what makes the decomposition possible at all.

C-band caveat carried from the plan: double-bounce at the wall-ground corner dominates
in dense urban fabric, so persistent-scatterer *heights* are a scatterer-position
analysis, not building heights. Only velocities are claimed.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

__all__ = [
    "ASCENDING_HEADING_DEG",
    "DESCENDING_HEADING_DEG",
    "LOSGeometry",
    "decompose_up_east",
    "decompose_up_east_sigma",
    "los_unit_vector",
    "mintpy_azimuth_to_heading",
    "project_to_los",
    "significance_flag",
]

#: Nominal Sentinel-1 flight headings (degrees clockwise from north) at this latitude.
ASCENDING_HEADING_DEG = 347.0
DESCENDING_HEADING_DEG = 193.0


@dataclass(frozen=True)
class LOSGeometry:
    """A line-of-sight unit vector, target to satellite, in ENU.

    Attributes:
        east: East component, dimensionless.
        north: North component, dimensionless.
        up: Up component, dimensionless.
    """

    east: np.ndarray
    north: np.ndarray
    up: np.ndarray

    def as_tuple(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return ``(east, north, up)``."""
        return self.east, self.north, self.up

    @property
    def is_unit(self) -> np.ndarray:
        """True where the vector has unit length to within 1e-9."""
        return np.abs(np.sqrt(self.east**2 + self.north**2 + self.up**2) - 1.0) < 1e-9


def los_unit_vector(
    incidence_deg: np.ndarray, heading_deg: np.ndarray, look: str = "right"
) -> LOSGeometry:
    """Build the LOS unit vector from incidence angle and flight heading.

    Args:
        incidence_deg: Incidence angle at the target, measured from the vertical.
            Sentinel-1 IW spans roughly 30-46°.
        heading_deg: Azimuth of the satellite's flight direction, degrees clockwise
            from north. Ascending ≈ 347°, descending ≈ 193°.
        look: ``"right"`` (Sentinel-1) or ``"left"``.

    Returns:
        A :class:`LOSGeometry` pointing from the ground target to the satellite.

    Raises:
        ValueError: on an unknown look side or an incidence angle outside (0°, 90°).
    """
    if look not in {"right", "left"}:
        raise ValueError(f"look must be 'right' or 'left', got {look!r}")

    inc = np.radians(np.asarray(incidence_deg, dtype=float))
    if np.any((inc <= 0) | (inc >= np.pi / 2)):
        raise ValueError("incidence angle must lie strictly between 0° and 90°")

    offset = -90.0 if look == "right" else 90.0
    theta = np.radians(np.asarray(heading_deg, dtype=float) + offset)

    return LOSGeometry(
        east=np.sin(inc) * np.sin(theta),
        north=np.sin(inc) * np.cos(theta),
        up=np.cos(inc) * np.ones_like(theta),
    )


def mintpy_azimuth_to_heading(azimuth_angle_deg: np.ndarray, look: str = "right") -> np.ndarray:
    """Convert MintPy's stored ``azimuthAngle`` into a flight heading.

    MintPy (following ISCE and ROI_PAC) records the azimuth of the ground-to-satellite
    direction measured from north with **anti-clockwise** positive. This module uses the
    flight heading, clockwise from north, and for a right-looking sensor the satellite
    sits 90° anti-clockwise from that heading as seen from the target. The two are
    therefore related by ``heading = 90 - azimuth`` (right-looking) or
    ``heading = -azimuth - 90`` (left-looking).

    Sanity check the result against :data:`ASCENDING_HEADING_DEG` and
    :data:`DESCENDING_HEADING_DEG` for the stack in hand: a Sentinel-1 heading that does
    not land near 347° or 193° means the convention has changed and the decomposition
    would silently flip the east component.

    Args:
        azimuth_angle_deg: MintPy ``azimuthAngle`` values, in degrees.
        look: ``"right"`` (Sentinel-1) or ``"left"``.

    Returns:
        Flight heading in degrees clockwise from north, wrapped to [0, 360).

    Raises:
        ValueError: on an unknown look side.
    """
    if look not in {"right", "left"}:
        raise ValueError(f"look must be 'right' or 'left', got {look!r}")
    az = np.asarray(azimuth_angle_deg, dtype=float)
    heading = 90.0 - az if look == "right" else -az - 90.0
    return np.mod(heading, 360.0)


def project_to_los(
    v_east: np.ndarray, v_north: np.ndarray, v_up: np.ndarray, geometry: LOSGeometry
) -> np.ndarray:
    """Project a 3D velocity onto the line of sight.

    Args:
        v_east: Eastward velocity, mm/yr.
        v_north: Northward velocity, mm/yr.
        v_up: Upward velocity, mm/yr.
        geometry: LOS geometry from :func:`los_unit_vector`.

    Returns:
        LOS velocity in mm/yr, positive towards the satellite.
    """
    return geometry.east * v_east + geometry.north * v_north + geometry.up * v_up


def decompose_up_east(
    v_los_asc: np.ndarray,
    v_los_desc: np.ndarray,
    geom_asc: LOSGeometry,
    geom_desc: LOSGeometry,
    min_determinant: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    """Recover vertical and east-west velocity from two geometries.

    SAR is nearly blind to north-south motion — both geometries fly close to
    north-south, so the north component of the LOS vector is small and the
    corresponding column of the system is almost degenerate. The standard assumption is
    therefore ``v_north = 0``. Real northward motion leaks into the estimated east and
    up components; that is a documented limitation, not a hidden one.

    Args:
        v_los_asc: Ascending LOS velocity, mm/yr.
        v_los_desc: Descending LOS velocity, mm/yr.
        geom_asc: Ascending LOS geometry.
        geom_desc: Descending LOS geometry.
        min_determinant: Below this, the two geometries are too similar to separate the
            components and the result is NaN rather than an amplified noise estimate.

    Returns:
        ``(v_up, v_east)`` in mm/yr.
    """
    ea, _, ua = geom_asc.as_tuple()
    ed, _, ud = geom_desc.as_tuple()

    det = ea * ud - ed * ua
    usable = np.abs(det) >= min_determinant
    safe_det = np.where(usable, det, np.nan)

    v_east = (np.asarray(v_los_asc, float) * ud - np.asarray(v_los_desc, float) * ua) / safe_det
    v_up = (ea * np.asarray(v_los_desc, float) - ed * np.asarray(v_los_asc, float)) / safe_det
    return v_up, v_east


def decompose_up_east_sigma(
    sigma_asc: np.ndarray,
    sigma_desc: np.ndarray,
    geom_asc: LOSGeometry,
    geom_desc: LOSGeometry,
    min_determinant: float = 0.05,
) -> tuple[np.ndarray, np.ndarray]:
    """Propagate per-geometry LOS uncertainties through the decomposition.

    Assumes the two geometries' errors are independent, which holds well enough for
    separately processed ascending and descending stacks.

    Args:
        sigma_asc: 1σ uncertainty of the ascending LOS velocity, mm/yr.
        sigma_desc: 1σ uncertainty of the descending LOS velocity, mm/yr.
        geom_asc: Ascending LOS geometry.
        geom_desc: Descending LOS geometry.
        min_determinant: As in :func:`decompose_up_east`.

    Returns:
        ``(sigma_up, sigma_east)`` in mm/yr.
    """
    ea, _, ua = geom_asc.as_tuple()
    ed, _, ud = geom_desc.as_tuple()

    det = ea * ud - ed * ua
    safe_det = np.where(np.abs(det) >= min_determinant, det, np.nan)
    sa = np.asarray(sigma_asc, dtype=float)
    sd = np.asarray(sigma_desc, dtype=float)

    sigma_east = np.sqrt((ud * sa) ** 2 + (ua * sd) ** 2) / np.abs(safe_det)
    sigma_up = np.sqrt((ed * sa) ** 2 + (ea * sd) ** 2) / np.abs(safe_det)
    return sigma_up, sigma_east


def significance_flag(velocity: np.ndarray, reference_sigma: float, k: float = 2.0) -> np.ndarray:
    """Flag velocities that exceed *k* times the stable-area spread.

    *reference_sigma* is the standard deviation of the velocity field over ground known
    to be stable, which absorbs residual atmospheric and orbital error. Using it rather
    than the formal per-pixel uncertainty keeps the flag honest.

    Args:
        velocity: Velocity field, mm/yr.
        reference_sigma: Spread of the same field over stable ground, mm/yr.
        k: Threshold in units of that spread.

    Returns:
        Boolean array; False where the velocity is NaN.

    Raises:
        ValueError: if *reference_sigma* is not positive.
    """
    if not reference_sigma > 0:
        raise ValueError("reference_sigma must be positive")
    v = np.asarray(velocity, dtype=float)
    return np.where(np.isfinite(v), np.abs(v) > k * reference_sigma, False)
