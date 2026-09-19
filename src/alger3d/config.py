"""Project configuration: a single, validated view of ``config/config.yaml``.

Nothing in this package hard-codes a tunable number. Everything comes from here, so
that a parameter change is a visible, reviewable diff rather than a buried constant.

Typical use::

    from alger3d.config import load_config

    cfg = load_config()
    cfg["crs"]["work"]                      # "EPSG:32631"
    cfg.get("heights.quantile_roof")        # 0.75
    cfg.path("interim", "dtm_fabdem.tif")   # <root>/data/01_interim/dtm_fabdem.tif
"""

from __future__ import annotations

import os
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

__all__ = ["Config", "ConfigError", "Variant", "find_root", "load_config"]

DEFAULT_CONFIG_RELPATH = Path("config") / "config.yaml"
ROOT_ENV_VAR = "ALGER3D_ROOT"
_ROOT_MARKERS = ("pyproject.toml", "config/config.yaml")

#: Licence classes, ordered from least to most restrictive.
LICENCE_CLASSES = ("open", "noncommercial", "restricted")


class ConfigError(RuntimeError):
    """Raised when the configuration is missing, malformed or internally inconsistent."""


_MISSING = object()


def find_root(start: Path | None = None) -> Path:
    """Locate the project root.

    Resolution order: the ``ALGER3D_ROOT`` environment variable, then the nearest
    ancestor of *start* (default: this file) containing both ``pyproject.toml`` and
    ``config/config.yaml``.

    Raises:
        ConfigError: if no candidate directory contains the project markers.
    """
    env_root = os.environ.get(ROOT_ENV_VAR)
    if env_root:
        root = Path(env_root).expanduser().resolve()
        if not root.is_dir():
            raise ConfigError(f"{ROOT_ENV_VAR}={env_root!r} is not a directory")
        return root

    here = (start or Path(__file__)).resolve()
    for candidate in (here, *here.parents):
        if candidate.is_dir() and all((candidate / m).exists() for m in _ROOT_MARKERS):
            return candidate
    raise ConfigError(
        f"could not find the project root above {here}; "
        f"expected a directory containing {' and '.join(_ROOT_MARKERS)}. "
        f"Set {ROOT_ENV_VAR} to point at it."
    )


@dataclass(frozen=True)
class Variant:
    """A licence-constrained output variant, e.g. ``_open`` or ``_research``.

    Attributes:
        name: Variant name as used in file suffixes (``open``, ``research``).
        allowed_licence_classes: Licence classes this variant may consume.
    """

    name: str
    allowed_licence_classes: tuple[str, ...]

    def allows(self, licence_class: str) -> bool:
        """Return True if a source of *licence_class* may feed this variant."""
        return licence_class in self.allowed_licence_classes

    @property
    def suffix(self) -> str:
        """File-name suffix for this variant, e.g. ``_open``."""
        return f"_{self.name}"


class Config(Mapping[str, Any]):
    """Read-only mapping over the configuration, plus path and variant helpers.

    Attributes:
        root: Absolute project root directory.
        source: Absolute path of the YAML file this was loaded from.
    """

    def __init__(self, data: Mapping[str, Any], root: Path, source: Path) -> None:
        self._data = dict(data)
        self.root = root
        self.source = source

    # -- Mapping protocol ----------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._data)

    def __len__(self) -> int:
        return len(self._data)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Config(project={self._data.get('project')!r}, root={self.root})"

    # -- Lookup --------------------------------------------------------------
    def get(self, key: str, default: Any = _MISSING) -> Any:
        """Look up a dotted key such as ``"heights.quantile_roof"``.

        Args:
            key: Dotted path through nested mappings.
            default: Returned if the key is absent. Omit it to make absence an error.

        Raises:
            ConfigError: if the key is absent and no *default* was given.
        """
        node: Any = self._data
        for part in key.split("."):
            if isinstance(node, Mapping) and part in node:
                node = node[part]
            elif default is _MISSING:
                raise ConfigError(f"missing configuration key {key!r} in {self.source}")
            else:
                return default
        return node

    # -- Paths ---------------------------------------------------------------
    def path(self, section: str, *parts: str | Path, mkdir: bool = True) -> Path:
        """Build an absolute path under one of the ``paths:`` entries.

        Args:
            section: Key under ``paths:`` (``raw``, ``interim``, ``processed``,
                ``outputs``, ``figures``, ``runs``, ``manifest``, ``registry``).
            *parts: Additional path components appended to it.
            mkdir: Create the parent directory of the result if it does not exist.

        Returns:
            Absolute path inside the project root.
        """
        base = self.get(f"paths.{section}")
        out = self.root / base
        for part in parts:
            out = out / part
        if mkdir:
            parent = out.parent if out.suffix else out
            parent.mkdir(parents=True, exist_ok=True)
        return out

    def figure_path(self, phase: str, name: str) -> Path:
        """Return ``reports/figures/<phase>/<name>``, creating the directory."""
        return self.path("figures", phase, name)

    # -- Variants ------------------------------------------------------------
    def variant(self, name: str | None = None) -> Variant:
        """Return the licence variant *name*, or the configured default.

        Raises:
            ConfigError: if the variant is not declared in ``variants:``.
        """
        name = name or self.get("variants.default")
        spec = self.get(f"variants.{name}", None)
        if spec is None:
            raise ConfigError(f"unknown output variant {name!r}; declare it under variants:")
        classes = tuple(spec.get("allowed_licence_classes", ()))
        unknown = set(classes) - set(LICENCE_CLASSES)
        if unknown:
            raise ConfigError(f"variant {name!r} allows unknown licence classes {sorted(unknown)}")
        return Variant(name=name, allowed_licence_classes=classes)

    def licence_class(self, source: str) -> str:
        """Return the declared licence class of a ``sources:`` entry.

        Raises:
            ConfigError: if the source declares no licence class. Unlabelled data may
                not be used, because its redistribution terms are unknown.
        """
        value = self.get(f"sources.{source}.licence_class", None)
        if value not in LICENCE_CLASSES:
            raise ConfigError(
                f"source {source!r} has licence_class={value!r}; expected one of {LICENCE_CLASSES}"
            )
        return value

    # -- Convenience ---------------------------------------------------------
    @property
    def work_crs(self) -> str:
        """Metric working CRS, e.g. ``"EPSG:32631"``."""
        return self.get("crs.work")

    @property
    def geo_crs(self) -> str:
        """Geographic storage CRS, e.g. ``"EPSG:4326"``."""
        return self.get("crs.geo")

    @property
    def seed(self) -> int:
        """Global random seed for every stochastic step."""
        return int(self.get("validation.seed"))


def _validate(data: Mapping[str, Any], source: Path) -> None:
    """Fail fast on a configuration that would produce silently wrong results."""
    required = ("project", "crs", "aoi", "paths", "heights", "validation")
    missing = [k for k in required if k not in data]
    if missing:
        raise ConfigError(f"{source}: missing top-level sections {missing}")

    heights = data["heights"]
    lo, hi = heights["min_height_m"], heights["max_height_m"]
    if not 0 < lo < hi:
        raise ConfigError(f"{source}: heights must satisfy 0 < min_height_m < max_height_m")
    for key in ("quantile_roof", "quantile_base"):
        q = heights[key]
        if not 0.0 <= q <= 1.0:
            raise ConfigError(f"{source}: heights.{key}={q} is not a quantile in [0, 1]")
    if heights["quantile_base"] >= heights["quantile_roof"]:
        raise ConfigError(
            f"{source}: heights.quantile_base must be below heights.quantile_roof "
            "(base is sampled low on the boundary, roof high on the core)"
        )

    tune = data["validation"]["tune_fraction"]
    if not 0.0 < tune < 1.0:
        raise ConfigError(f"{source}: validation.tune_fraction={tune} must be in (0, 1)")


def load_config(path: str | Path | None = None, root: Path | None = None) -> Config:
    """Load and validate the project configuration.

    Args:
        path: Configuration file. Defaults to ``<root>/config/config.yaml``.
        root: Project root. Defaults to :func:`find_root`.

    Returns:
        A validated :class:`Config`.

    Raises:
        ConfigError: if the file is missing, unparseable or internally inconsistent.
    """
    root = (root or find_root()).resolve()
    source = Path(path) if path else root / DEFAULT_CONFIG_RELPATH
    if not source.is_absolute():
        source = root / source
    if not source.exists():
        raise ConfigError(f"configuration file not found: {source}")

    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:  # pragma: no cover - depends on a malformed file
        raise ConfigError(f"{source}: could not parse YAML: {exc}") from exc
    if not isinstance(data, Mapping):
        raise ConfigError(f"{source}: top level must be a mapping, got {type(data).__name__}")

    _validate(data, source)
    return Config(data, root=root, source=source)
