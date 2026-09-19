"""The configuration is the only source of tunable numbers, so it must be strict."""

from __future__ import annotations

import pytest
import yaml

from alger3d.config import Config, ConfigError, find_root, load_config


def test_root_discovery_finds_the_project(cfg):
    assert (cfg.root / "pyproject.toml").exists()
    assert (cfg.root / "config" / "config.yaml").exists()


def test_root_env_var_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("ALGER3D_ROOT", str(tmp_path))
    assert find_root() == tmp_path.resolve()


def test_root_env_var_must_be_a_directory(monkeypatch, tmp_path):
    monkeypatch.setenv("ALGER3D_ROOT", str(tmp_path / "nope"))
    with pytest.raises(ConfigError, match="not a directory"):
        find_root()


def test_dotted_lookup(cfg):
    assert cfg.get("crs.work") == "EPSG:32631"
    assert cfg.get("heights.quantile_roof") == 0.75


def test_missing_key_without_default_raises(cfg):
    with pytest.raises(ConfigError, match="missing configuration key"):
        cfg.get("heights.does_not_exist")


def test_missing_key_with_default_returns_it(cfg):
    assert cfg.get("heights.does_not_exist", 7) == 7


def test_path_is_absolute_and_inside_the_root(cfg):
    p = cfg.path("interim", "dtm_fabdem.tif", mkdir=False)
    assert p.is_absolute()
    assert p.is_relative_to(cfg.root)
    assert p.name == "dtm_fabdem.tif"


def test_open_variant_excludes_restricted_licences(cfg):
    open_variant = cfg.variant("open")
    assert open_variant.allows("open")
    assert not open_variant.allows("noncommercial")
    assert not open_variant.allows("restricted")
    assert open_variant.suffix == "_open"


def test_research_variant_allows_everything(cfg):
    research = cfg.variant("research")
    assert all(research.allows(c) for c in ("open", "noncommercial", "restricted"))


def test_unknown_variant_raises(cfg):
    with pytest.raises(ConfigError, match="unknown output variant"):
        cfg.variant("commercial")


def test_fabdem_is_declared_non_commercial(cfg):
    """R4 in the risk register: FABDEM must never be mistaken for an open input."""
    assert cfg.licence_class("fabdem") == "noncommercial"


def test_every_declared_source_has_a_licence_class(cfg):
    for source in cfg["sources"]:
        assert cfg.licence_class(source) in ("open", "noncommercial", "restricted")


def _write_config(tmp_path, data):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
    (tmp_path / "config").mkdir(exist_ok=True)
    path = tmp_path / "config" / "config.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def test_validation_rejects_inverted_height_bounds(tmp_path, cfg):
    data = dict(cfg)
    data["heights"] = {**data["heights"], "min_height_m": 200, "max_height_m": 10}
    _write_config(tmp_path, data)
    with pytest.raises(ConfigError, match="min_height_m < max_height_m"):
        load_config(root=tmp_path)


def test_validation_rejects_base_quantile_above_roof_quantile(tmp_path, cfg):
    data = dict(cfg)
    data["heights"] = {**data["heights"], "quantile_base": 0.9, "quantile_roof": 0.5}
    _write_config(tmp_path, data)
    with pytest.raises(ConfigError, match="quantile_base must be below"):
        load_config(root=tmp_path)


def test_validation_rejects_missing_sections(tmp_path):
    _write_config(tmp_path, {"project": "x"})
    with pytest.raises(ConfigError, match="missing top-level sections"):
        load_config(root=tmp_path)


def test_config_is_a_read_only_mapping(cfg):
    assert isinstance(cfg, Config)
    assert "crs" in cfg
    assert not hasattr(cfg, "__setitem__")
