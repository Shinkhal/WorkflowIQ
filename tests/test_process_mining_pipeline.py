import json

import pytest

from aiml.process_mining import pipeline
from aiml.process_mining.manifest import (
    file_sha256,
    snapshot_manifest,
    write_manifest,
)


@pytest.fixture
def snapshot(tmp_path):
    directory = tmp_path / "snapshot"
    directory.mkdir()

    for filename in pipeline.REQUIRED_FILES:
        (directory / filename).write_bytes(b"synthetic input")

    return directory


def test_pipeline_rejects_missing_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(
        pipeline.shutil, "which", lambda _: "dot"
    )

    with pytest.raises(FileNotFoundError):
        pipeline.run_pipeline(
            tmp_path / "missing",
            tmp_path / "reports",
        )


def test_pipeline_preserves_existing_output(
    snapshot, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        pipeline.shutil, "which", lambda _: "dot"
    )

    output = tmp_path / "reports"
    output.mkdir()

    existing = output / "existing.txt"
    existing.write_text("preserve me", encoding="utf-8")

    with pytest.raises(FileExistsError):
        pipeline.run_pipeline(snapshot, output)

    assert existing.read_text(encoding="utf-8") == "preserve me"


def test_failed_pipeline_does_not_publish(
    snapshot, tmp_path, monkeypatch
):
    monkeypatch.setattr(
        pipeline.shutil, "which", lambda _: "dot"
    )

    def fail_module(*args):
        raise RuntimeError("Synthetic execution failure")

    monkeypatch.setattr(pipeline, "run_module", fail_module)

    output = tmp_path / "reports"

    with pytest.raises(RuntimeError):
        pipeline.run_pipeline(snapshot, output)

    assert not output.exists()
    assert not list(tmp_path.glob(".process-mining-*"))


def test_manifest_records_output_checksum(snapshot, tmp_path):
    output = tmp_path / "reports"
    output.mkdir()

    report = output / "report.csv"
    report.write_text("activity,count\nA,10\n", encoding="utf-8")

    write_manifest(
        snapshot,
        output,
        snapshot_manifest(snapshot),
        min_cases=100,
        noise_threshold=0.1,
    )

    manifest = json.loads(
        (output / "run_manifest.json").read_text(
            encoding="utf-8"
        )
    )

    assert manifest["output_file_count"] == 1
    assert manifest["configuration"]["min_cases"] == 100
    assert (
        manifest["output_files"]["report.csv"]["sha256"]
        == file_sha256(report)
    )


def test_manifest_rejects_changed_snapshot(snapshot, tmp_path):
    inputs = snapshot_manifest(snapshot)

    (snapshot / "clean_events.parquet").write_bytes(
        b"modified input"
    )

    output = tmp_path / "reports"
    output.mkdir()

    with pytest.raises(RuntimeError, match="snapshot changed"):
        write_manifest(snapshot, output, inputs, 100, 0.1)

    assert not (output / "run_manifest.json").exists()