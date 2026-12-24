"""Regression tests for model snapshots, split membership and PNML provenance."""

import shutil

import pytest

from aiml.process_mining.manifest import snapshot_manifest
from aiml.process_mining.provenance import (
    PETRI_NET_FILENAME,
    build_model_provenance,
    case_ids_sha256,
    verify_model_provenance,
)


@pytest.fixture
def model_inputs(tmp_path):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    for name in ("clean_events.parquet", "prediction_events.parquet", "case_summary.parquet"):
        (snapshot / name).write_bytes(b"synthetic input")
    model_dir = tmp_path / "models"
    model_dir.mkdir()
    (model_dir / PETRI_NET_FILENAME).write_bytes(b"synthetic model")
    train, test = {"a", "b"}, {"c", "d"}
    metadata = {
        "model_provenance": build_model_provenance(
            snapshot, model_dir, snapshot_manifest(snapshot), train, test
        )
    }
    return snapshot, model_dir, metadata, train, test


def test_membership_fingerprint_is_order_independent():
    assert case_ids_sha256({"a", "b"}) == case_ids_sha256({"b", "a"})
    assert case_ids_sha256({"a", "b"}) != case_ids_sha256({"a", "c"})


def test_same_snapshot_can_be_relocated(model_inputs, tmp_path):
    snapshot, model_dir, metadata, train, test = model_inputs
    relocated = tmp_path / "copy"
    shutil.copytree(snapshot, relocated)
    verify_model_provenance(relocated, model_dir, metadata, train, test)


def test_modified_snapshot_rejected(model_inputs):
    snapshot, model_dir, metadata, train, test = model_inputs
    (snapshot / "prediction_events.parquet").write_bytes(b"synthetic INPUT")
    with pytest.raises(ValueError, match="Snapshot checksum"):
        verify_model_provenance(snapshot, model_dir, metadata, train, test)


def test_equal_size_changed_split_rejected(model_inputs):
    snapshot, model_dir, metadata, _, _ = model_inputs
    with pytest.raises(ValueError, match="Case membership"):
        verify_model_provenance(snapshot, model_dir, metadata, {"a", "c"}, {"b", "d"})


def test_modified_petri_net_rejected(model_inputs):
    snapshot, model_dir, metadata, train, test = model_inputs
    (model_dir / PETRI_NET_FILENAME).write_bytes(b"synthetic MODEL")
    with pytest.raises(ValueError, match="Petri net checksum"):
        verify_model_provenance(snapshot, model_dir, metadata, train, test)


def test_legacy_metadata_rejected(model_inputs):
    snapshot, model_dir, _, train, test = model_inputs
    with pytest.raises(ValueError, match="Regenerate"):
        verify_model_provenance(snapshot, model_dir, {}, train, test)


def test_snapshot_changed_during_discovery(model_inputs):
    snapshot, model_dir, metadata, train, test = model_inputs
    (snapshot / "case_summary.parquet").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="changed during model discovery"):
        build_model_provenance(
            snapshot, model_dir, metadata["model_provenance"]["input_files"], train, test
        )
