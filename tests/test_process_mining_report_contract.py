"""Verify the complete process-mining bundle and publication boundary."""

import json
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from aiml.process_mining.manifest import describe_file
from aiml.process_mining.pipeline import run_pipeline
from aiml.process_mining.report_contract import (
    REPORT_CONTRACT_VERSION,
    REQUIRED_REPORTS,
    validate_cell,
    validate_csv,
    validate_report_bundle,
)


def test_report_inventory_has_29_files():
    assert len(REQUIRED_REPORTS) == 29


def test_missing_artifacts_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="Report inventory mismatch"):
        validate_report_bundle(tmp_path)


def test_wrong_csv_header_rejected(tmp_path):
    path = tmp_path / "activity.csv"
    path.write_text("wrong,event_count\nA,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CSV schema mismatch"):
        validate_csv(path, "activity:s event_count:i")


def test_wrong_csv_value_rejected(tmp_path):
    path = tmp_path / "activity.csv"
    path.write_text("activity,event_count\nA,unknown\n", encoding="utf-8")
    with pytest.raises(ValueError, match="field event_count"):
        validate_csv(path, "activity:s event_count:i")


def test_optional_values_and_finite_numbers():
    validate_cell("", "f?")
    validate_cell("", "s?")
    with pytest.raises(ValueError):
        validate_cell("nan", "f")
    with pytest.raises(ValueError):
        validate_cell("2016-01-01T00:00:00", "t")


def test_complete_pipeline_publishes_verified_bundle(tmp_path):
    snapshot = tmp_path / "snapshot"
    snapshot.mkdir()
    events = []
    cases = []
    start = datetime(2016, 1, 1, tzinfo=UTC)
    for index in range(6):
        case_id = f"synthetic-{index}"
        day = start + timedelta(days=index * 2)
        activities = [
            ("A_Create Application", "complete", "r1"),
            ("A_Complete", "complete", "r1"),
            ("W_Validate application", "schedule", "r1"),
            ("W_Validate application", "start", "r2"),
            ("A_Validating", "complete", "r2"),
            ("A_Pending", "complete", "r2"),
        ]
        for position, (activity, lifecycle, resource) in enumerate(activities):
            events.append({
                "case_id": case_id,
                "event_index": position,
                "activity": activity,
                "lifecycle": lifecycle,
                "resource_id": resource,
                "timestamp": day + timedelta(hours=position),
            })
        cases.append({
            "case_id": case_id,
            "case_status": "pending",
            "start_timestamp": day,
            "terminal_timestamp": day + timedelta(hours=5),
            "tat_hours": 5.0,
        })
    event_frame = pd.DataFrame(events)
    event_frame.to_parquet(snapshot / "clean_events.parquet", index=False)
    event_frame.to_parquet(snapshot / "prediction_events.parquet", index=False)
    pd.DataFrame(cases).to_parquet(snapshot / "case_summary.parquet", index=False)

    output = tmp_path / "reports"
    run_pipeline(snapshot, output, min_cases=1)

    manifest = json.loads((output / "run_manifest.json").read_text(encoding="utf-8"))
    assert manifest["report_contract_version"] == REPORT_CONTRACT_VERSION
    assert manifest["output_file_count"] == 29
    assert set(manifest["output_files"]) == REQUIRED_REPORTS
    assert {
        path.relative_to(output).as_posix()
        for path in output.rglob("*")
        if path.is_file()
    } == REQUIRED_REPORTS | {"run_manifest.json"}
    for name, metadata in manifest["output_files"].items():
        assert describe_file(output / name) == metadata
    assert not list(tmp_path.glob(".process-mining-*"))
