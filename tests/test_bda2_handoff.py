import json
from datetime import UTC, datetime
from pathlib import Path
from shutil import copyfile

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

from bigdata.batch.run_bpi2017 import run_batch
from bigdata.ingestion.ingest_bpi2017 import EVENT_SCHEMA, ExpectedCounts
from bigdata.quality.curate_events import curate


@pytest.fixture
def snapshot(tmp_path):
    pytest.importorskip("duckdb", reason="Optional local BDA 2 review dependencies")
    fixture = Path(__file__).with_name("fixtures") / "bda2_demo.xml"
    copyfile(fixture, tmp_path / "BPI Challenge 2017.xes")
    destination = tmp_path / "snapshot"
    run_batch(tmp_path, destination, key=b"d" * 32, scope="synthetic-test", key_version="v1",
              expected=ExpectedCounts(3, 9, "Synthetic test reference"), verify_sql=True)
    return destination


def test_batch_records_provenance_and_produces_queryable_tables(snapshot):
    from bigdata.warehouse.query_snapshot import query_analytics

    ingestion = json.loads((snapshot / "ingestion_report.json").read_text(encoding="utf-8"))
    assert ingestion["expected_counts_source"] == "Synthetic test reference"
    validation = json.loads((snapshot / "validation_report.json").read_text(encoding="utf-8"))
    assert validation["table_rows"] == {
        "clean_events": 8, "rejected_events": 1, "case_summary": 3, "prediction_events": 7,
    }
    assert validation["staging_identity_checked"] is True
    assert not any(validation["violations"].values())
    outcomes = {row["case_status"]: row for row in query_analytics(snapshot, "case_outcomes")}
    assert outcomes["pending"]["mean_completed_tat_hours"] == 1.0
    assert outcomes["ambiguous"]["mean_completed_tat_hours"] is None
    assert query_analytics(snapshot, "daily_application_flow")[0]["observed_creations"] == 2
    assert sum(row["events"] for row in query_analytics(snapshot, "activity_volume")) == 8


def test_independent_checks_detect_wrong_values_even_when_counts_match(snapshot):
    from bigdata.quality.validate_snapshot import validate_snapshot

    path = snapshot / "prediction_events.parquet"
    table = pq.read_table(path)
    changes = ["A_Fabricated Activity", *table["activity"].to_pylist()[1:]]
    changed = table.set_column(table.schema.get_field_index("activity"),
                               table.schema.field("activity"), pa.array(changes))
    pq.write_table(changed, path)

    with pytest.raises(ValueError, match="prediction_row_differences"):
        validate_snapshot(snapshot)


def test_case_less_reject_does_not_create_a_case(tmp_path):
    pytest.importorskip("duckdb", reason="Optional local BDA 2 review dependencies")
    from bigdata.quality.validate_snapshot import validate_snapshot

    staging = tmp_path / "staged.parquet"
    pq.write_table(pa.Table.from_pylist([{"case_id": "\t  "}], schema=EVENT_SCHEMA), staging)
    snapshot = tmp_path / "standalone"
    curate(staging, snapshot, key=b"e" * 32, scope="synthetic-test", key_version="v1")

    result = validate_snapshot(snapshot, staging=staging)
    assert result["table_rows"]["case_summary"] == 0
    assert result["table_rows"]["rejected_events"] == 1

    pq.write_table(pa.Table.from_pylist([{"case_id": "\t  ", "activity": "Changed"}],
                                        schema=EVENT_SCHEMA), staging)
    with pytest.raises(ValueError, match="staging_identity_differences"):
        validate_snapshot(snapshot, staging=staging)


def test_replay_retry_and_conflicts(snapshot, tmp_path):
    from bigdata.streaming.reconcile_replay import REPLAY_COLUMNS, reconcile_replay

    start = datetime(2016, 1, 1, 9, tzinfo=UTC)
    end = datetime(2016, 1, 1, 10, tzinfo=UTC)
    clean = pq.read_table(snapshot / "clean_events.parquet", columns=list(REPLAY_COLUMNS))
    window = clean.filter(pc.and_(pc.greater_equal(clean["timestamp"], start),
                                  pc.less(clean["timestamp"], end)))
    received = tmp_path / "received"
    received.mkdir()
    retry = received / "retry.parquet"
    batch = received / "batch.parquet"
    pq.write_table(window, batch)
    first = reconcile_replay(snapshot, received, start, end)
    assert first["passed"] and first["expected_rows"] == first["received_rows"] == 6

    pq.write_table(window.slice(0, 1), retry)
    restarted = reconcile_replay(snapshot, received, start, end)
    assert restarted["passed"] and restarted["identical_duplicate_rows"] == 1
    assert restarted["received_unique_ids"] == first["received_unique_ids"]

    conflict = window.slice(0, 1).set_column(
        window.schema.get_field_index("activity"), window.schema.field("activity"),
        pa.array(["A_Conflicting Activity"]),
    )
    pq.write_table(conflict, retry)
    disputed = reconcile_replay(snapshot, received, start, end)
    assert not disputed["passed"]
    assert disputed["conflicting_ids"] == disputed["mismatched_payloads"] == 1

    retry.unlink()
    pq.write_table(clean, batch)
    outside = reconcile_replay(snapshot, received, start, end)
    assert not outside["passed"]
    assert outside["unexpected_ids"] == outside["out_of_window_rows"] == 2

    pq.write_table(window.slice(1), batch)
    missing = reconcile_replay(snapshot, received, start, end)
    assert not missing["passed"] and missing["missing_ids"] == 1
