"""ALGER-3D — remote-only 3D reconstruction and diagnostic benchmark for Algiers.

Logic lives here; notebooks orchestrate. The conventions every module upholds:

* Metric work happens in ``EPSG:32631``; absolute elevations are EGM2008 orthometric.
* ``h_*`` is height above ground, ``z_*`` is absolute elevation, ``*_ell`` is
  ellipsoidal. These never mix silently — conversions raise if they cannot be done.
* Parameters come from ``config/config.yaml``, never from constants in code.
* Reported numbers go through :mod:`alger3d.registry`, never a keyboard.

Submodules are imported lazily so that ``import alger3d`` stays cheap and does not
require the full geospatial stack to be installed for, say, the ledger tooling.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

__version__ = "0.1.0"

_LAZY_MODULES = (
    "aoi",
    "config",
    "crs",
    "diagnostics",
    "export",
    "heights",
    "icesat2",
    "insar",
    "logging_utils",
    "manifest",
    "morphometrics",
    "qa",
    "raster",
    "registry",
    "streetlevel",
    "terrain",
    "validation",
    "viz",
)

if TYPE_CHECKING:  # pragma: no cover
    from alger3d import (  # noqa: F401
        aoi,
        config,
        crs,
        diagnostics,
        export,
        heights,
        icesat2,
        insar,
        logging_utils,
        manifest,
        morphometrics,
        qa,
        raster,
        registry,
        streetlevel,
        terrain,
        validation,
        viz,
    )

__all__ = ["__version__", *_LAZY_MODULES]


def __getattr__(name: str) -> Any:
    """Import a submodule on first access (PEP 562)."""
    if name in _LAZY_MODULES:
        module = importlib.import_module(f"alger3d.{name}")
        globals()[name] = module
        return module
    raise AttributeError(f"module 'alger3d' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(__all__)
