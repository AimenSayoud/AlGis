"""The metrics registry is the only permitted source of reported numbers."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from alger3d import registry
from alger3d.registry import RegistryError


def test_round_trip(tmp_cfg):
    registry.put(tmp_cfg, "p6.casbah.h_ens.mae", 3.14, "p6b", note="test split")
    assert registry.get(tmp_cfg, "p6.casbah.h_ens.mae") == 3.14


def test_entry_records_provenance(tmp_cfg):
    registry.put(tmp_cfg, "p6.all.h_ens.mae", 2.0, "p6b", note="held-out split")
    entry = registry.load(tmp_cfg)["p6.all.h_ens.mae"]
    assert entry["phase"] == "p6b"
    assert entry["note"] == "held-out split"
    assert entry["written_utc"].endswith("+00:00")


def test_missing_registry_loads_as_empty(tmp_cfg):
    assert registry.load(tmp_cfg) == {}
    assert registry.get(tmp_cfg, "nothing.here") is None


def test_numpy_scalars_are_stored_as_plain_json(tmp_cfg):
    registry.put(tmp_cfg, "p5.all.h_ens.n", np.int64(42), "p5")
    registry.put(tmp_cfg, "p5.all.h_ens.share", np.float64(0.95), "p5")
    raw = json.loads(registry.path(tmp_cfg).read_text())
    assert raw["p5.all.h_ens.n"]["value"] == 42
    assert raw["p5.all.h_ens.share"]["value"] == 0.95


def test_nan_is_stored_as_null_not_as_a_string(tmp_cfg):
    registry.put(tmp_cfg, "p6.casbah.h_vhr.mae", float("nan"), "p6b")
    assert registry.get(tmp_cfg, "p6.casbah.h_vhr.mae") is None


def test_infinite_values_are_refused(tmp_cfg):
    with pytest.raises(RegistryError, match="infinite"):
        registry.put(tmp_cfg, "p6.all.h_ens.mae", float("inf"), "p6b")


@pytest.mark.parametrize("key", ["nodots", "P6.Casbah.MAE", "p6 .casbah", "p6..mae", ""])
def test_malformed_keys_are_rejected(tmp_cfg, key):
    with pytest.raises(RegistryError, match="invalid registry key"):
        registry.put(tmp_cfg, key, 1.0, "p6b")


def test_overwriting_a_key_replaces_it_rather_than_appending(tmp_cfg):
    registry.put(tmp_cfg, "p6.all.h_ens.mae", 1.0, "p6b")
    registry.put(tmp_cfg, "p6.all.h_ens.mae", 2.0, "p6b")
    assert registry.get(tmp_cfg, "p6.all.h_ens.mae") == 2.0
    assert len(registry.load(tmp_cfg)) == 1


def test_put_table_writes_one_key_per_cell_and_slugifies_labels(tmp_cfg):
    table = pd.DataFrame(
        [
            {"district": "Bab El Oued", "source": "h_ens", "mae": 3.14159, "n": 42},
            {"district": "Casbah", "source": "h_ens", "mae": 7.5, "n": 40},
        ]
    )
    written = registry.put_table(tmp_cfg, table, ["district", "source"], ["mae", "n"], "p6", "p6b")
    assert written == 4
    assert registry.get(tmp_cfg, "p6.bab_el_oued.h_ens.mae") == 3.14
    assert registry.get(tmp_cfg, "p6.casbah.h_ens.n") == 40


def test_keys_can_be_filtered_by_prefix(tmp_cfg):
    registry.put(tmp_cfg, "p5.all.h_ens.n", 1, "p5")
    registry.put(tmp_cfg, "p6.all.h_ens.n", 2, "p6b")
    assert registry.keys(tmp_cfg, "p6.") == ["p6.all.h_ens.n"]


def test_registry_renders_as_a_tidy_frame(tmp_cfg):
    registry.put(tmp_cfg, "p6.all.h_ens.mae", 3.0, "p6b", note="n")
    frame = registry.to_frame(tmp_cfg)
    assert list(frame.columns) == ["key", "value", "phase", "note", "written_utc"]
    assert frame.loc[0, "value"] == 3.0


def test_corrupt_registry_raises_rather_than_silently_resetting(tmp_cfg):
    registry.path(tmp_cfg).write_text("{not json", encoding="utf-8")
    with pytest.raises(RegistryError, match="not valid JSON"):
        registry.load(tmp_cfg)


def test_write_is_atomic_leaving_no_temporary_file(tmp_cfg):
    registry.put(tmp_cfg, "p6.all.h_ens.mae", 1.0, "p6b")
    leftovers = list(registry.path(tmp_cfg).parent.glob("*.tmp"))
    assert leftovers == []
