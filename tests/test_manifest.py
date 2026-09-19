"""Provenance for every raw file, and the sources that may never become one."""

from __future__ import annotations

import pytest

from alger3d import manifest
from alger3d.manifest import ManifestError


@pytest.fixture
def raw_file(tmp_cfg):
    path = tmp_cfg.path("raw", "glo30", "dem.tif")
    path.write_bytes(b"not really a geotiff")
    return path


def test_register_records_checksum_and_size(tmp_cfg, raw_file):
    row = manifest.register(
        tmp_cfg,
        raw_file,
        "Copernicus DEM GLO-30",
        "s3://copernicus-dem-30m/x",
        "Copernicus DEM licence",
        "open",
        version="2021",
    )
    assert row.path == "data/00_raw/glo30/dem.tif"
    assert len(row.sha256) == 64
    assert row.bytes == raw_file.stat().st_size
    assert row.retrieved_utc.endswith("+00:00")


def test_rows_round_trip_through_the_csv(tmp_cfg, raw_file):
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open")
    rows = manifest.read(tmp_cfg)
    assert len(rows) == 1
    assert rows[0].source == "GLO-30"
    assert rows[0].licence_class == "open"


def test_re_registering_updates_rather_than_duplicating(tmp_cfg, raw_file):
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open", version="1")
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open", version="2")
    rows = manifest.read(tmp_cfg)
    assert len(rows) == 1
    assert rows[0].version == "2"


def test_verify_detects_a_modified_raw_file(tmp_cfg, raw_file):
    """00_raw is immutable; an edit must show up, not pass quietly."""
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open")
    raw_file.write_bytes(b"tampered")
    result = manifest.verify(tmp_cfg)
    assert result["changed"] == ["data/00_raw/glo30/dem.tif"]
    with pytest.raises(ManifestError, match="out of sync"):
        manifest.verify(tmp_cfg, strict=True)


def test_verify_detects_a_deleted_raw_file(tmp_cfg, raw_file):
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open")
    raw_file.unlink()
    assert manifest.verify(tmp_cfg)["missing"] == ["data/00_raw/glo30/dem.tif"]


def test_verify_passes_on_an_untouched_file(tmp_cfg, raw_file):
    manifest.register(tmp_cfg, raw_file, "GLO-30", "s3://x", "Copernicus", "open")
    assert manifest.verify(tmp_cfg, strict=True)["ok"] == ["data/00_raw/glo30/dem.tif"]


@pytest.mark.parametrize(
    "source", ["Google Earth Pro", "google earth", "Google Maps satellite", "Google Satellite"]
)
def test_google_imagery_can_never_be_registered_as_data(tmp_cfg, raw_file, source):
    """ADR-0003: Google is visual QA only and must not enter the manifest."""
    with pytest.raises(ManifestError, match="visual QA only"):
        manifest.register(tmp_cfg, raw_file, source, "-", "Google ToS", "open")


def test_an_unknown_licence_class_is_rejected(tmp_cfg, raw_file):
    with pytest.raises(ManifestError, match="licence_class must be"):
        manifest.register(tmp_cfg, raw_file, "X", "-", "Some licence", "public-domain-ish")


def test_registering_a_missing_file_is_refused(tmp_cfg):
    with pytest.raises(ManifestError, match="does not exist"):
        manifest.register(tmp_cfg, tmp_cfg.root / "nope.tif", "X", "-", "L", "open")


def test_registering_a_file_outside_the_project_is_refused(tmp_cfg, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "x.tif"
    outside.write_bytes(b"x")
    with pytest.raises(ManifestError, match="outside the project root"):
        manifest.register(tmp_cfg, outside, "X", "-", "L", "open")


def test_checksum_is_stable_across_calls(tmp_cfg, raw_file):
    assert manifest.sha256(raw_file) == manifest.sha256(raw_file)


def test_empty_manifest_reads_as_an_empty_list(tmp_cfg):
    assert manifest.read(tmp_cfg) == []
