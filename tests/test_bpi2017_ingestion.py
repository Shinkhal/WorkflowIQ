import gzip
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from pm4py import read_xes

from bigdata.batch import run_bpi2017
from bigdata.ingestion import ingest_bpi2017

FIXTURES = Path(__file__).resolve().parent / "fixtures"
OUTPUT = Path("data/processed/events.parquet")


def stage_sample_log(project_root, *, compressed=False, expected_events=7):
    raw_dir = project_root / "data" / "raw"
    raw_dir.mkdir(parents=True)
    xes = (FIXTURES / "bpi2017_events.xml").read_bytes()
    if compressed:
        (raw_dir / "BPI Challenge 2017.xes.gz").write_bytes(gzip.compress(xes))
    else:
        (raw_dir / "BPI Challenge 2017.xes").write_bytes(xes)
    (raw_dir / "DATA.xml").write_text(
        "<dataset>"
        "<number_of_traces>2</number_of_traces>"
        f"<number_of_events>{expected_events}</number_of_events>"
        "</dataset>",
        encoding="utf-8",
    )


@pytest.fixture
def existing_parquet(tmp_path):
    output = tmp_path / OUTPUT
    output.parent.mkdir(parents=True)
    table = pa.Table.from_pylist([{"case_id": "previous-case"}], schema=ingest_bpi2017.EVENT_SCHEMA)
    pq.write_table(table, output)
    return output


@pytest.mark.parametrize("compressed", [False, True], ids=["xes", "xes-gzip"])
def test_ingests_xes_to_verified_parquet(tmp_path, monkeypatch, compressed):
    stage_sample_log(tmp_path, compressed=compressed)
    monkeypatch.chdir(tmp_path)

    ingest_bpi2017.main()

    table = pq.read_table(tmp_path / OUTPUT)
    assert table.schema.equals(ingest_bpi2017.EVENT_SCHEMA)
    assert table.schema.field("timestamp").type == pa.timestamp("us", tz="UTC")
    assert table.schema.field("event_index").type == pa.int32()
    assert table.num_rows == 7
    report = json.loads((tmp_path / OUTPUT.parent / "ingestion_report.json").read_text())
    assert report["source_events"] == report["event_rows"] == 7
    assert not any(report["count_differences"].values())
    rows = table.to_pylist()
    assert [row["case_id"] for row in rows] == ["0001"] * 6 + ["0002"]
    first_case = rows[:6]
    assert [row["source_order"] for row in first_case] == [1, 2, 3, 0, 4, 5]
    assert [row["event_index"] for row in first_case] == list(range(6))
    assert rows[-1]["event_index"] == 0
    assert [row["timestamp"] for row in first_case] == [
        datetime(2016, 1, 1, 8, tzinfo=UTC),
        datetime(2016, 1, 1, 8, tzinfo=UTC),
        datetime(2016, 1, 1, 8, tzinfo=UTC),
        datetime(2016, 1, 1, 9, tzinfo=UTC),
        datetime(2016, 1, 1, 10, tzinfo=UTC),
        datetime(2016, 1, 1, 11, tzinfo=UTC),
    ]
    offer = first_case[3]
    assert offer["event_id"] == "bpi2017:0001:0"
    assert offer["offer_id"] == "0009"
    assert offer["requested_amount"] == 1000.0
    assert offer["offered_amount"] == 900.0
    assert offer["resource"] == offer["resource_id"] == "test-resource"
    assert offer["lifecycle_transition"] == offer["lifecycle"] == "complete"
    assert first_case[0]["offer_id"] is None


def test_flags_duplicate_payloads_and_event_ids_across_cases(tmp_path, monkeypatch, capsys):
    stage_sample_log(tmp_path)
    monkeypatch.chdir(tmp_path)

    ingest_bpi2017.main()

    stdout = capsys.readouterr().out
    audit, _ = json.JSONDecoder().raw_decode(stdout[stdout.index("{"):])
    assert audit["repeated_payloads"] == 1
    assert audit["repeated_source_event_ids"] == 2
    assert audit["suspected_duplicate_rows"] == 3

    rows = pq.read_table(tmp_path / OUTPUT).to_pylist()
    assert len(rows) == len({row["event_id"] for row in rows}) == 7
    assert [
        (row["case_id"], row["source_order"], row["source_event_id"])
        for row in rows
        if row["suspected_duplicate"]
    ] == [("0001", 3, "event-004"), ("0001", 5, "event-005"), ("0002", 0, "event-001")]


def test_reports_missing_fields_and_invalid_timestamps(tmp_path):
    log = read_xes(
        str(FIXTURES / "bpi2017_invalid_fields.xml"),
        variant="iterparse",
        return_legacy_log_object=True,
        timestamp_sort=False,
        show_progress_bar=False,
    )
    output = tmp_path / "events.parquet"

    audit = ingest_bpi2017.write_events(log, output)

    assert audit["missing_case_id_traces"] == 1
    assert audit["missing_case_ids"] == 3
    assert audit["missing_activities"] == 1
    assert audit["missing_or_invalid_timestamps"] == 2
    assert audit["repeated_source_event_ids"] == 0
    rows = pq.read_table(output).to_pylist()
    assert [row["source_order"] for row in rows] == [2, 0, 1]
    assert [row["case_id"] for row in rows] == [None, None, None]
    assert [row["activity"] for row in rows] == ["A_Create Application", None, "A_Submitted"]
    assert [row["timestamp"] for row in rows] == [
        datetime(2016, 1, 1, 8, tzinfo=UTC),
        None,
        None,
    ]


def test_verifier_rejects_wrong_parquet_schema(tmp_path):
    output = tmp_path / "wrong_schema.parquet"
    pq.write_table(pa.table({"case_id": ["0001"]}), output)

    with pytest.raises(ValueError, match="Parquet schema differs"):
        ingest_bpi2017.verify_parquet(output, expected_cases=1, expected_events=1)


@pytest.mark.parametrize(("expected_cases", "expected_events"), [(2, 1), (1, 2)])
def test_verifier_rejects_wrong_parquet_counts(existing_parquet, expected_cases, expected_events):
    with pytest.raises(ValueError, match="Parquet readback has 1 cases and 1 events"):
        ingest_bpi2017.verify_parquet(existing_parquet, expected_cases, expected_events)


def test_count_mismatch_preserves_previous_output(tmp_path, monkeypatch, existing_parquet):
    stage_sample_log(tmp_path, expected_events=8)
    monkeypatch.chdir(tmp_path)
    previous_contents = existing_parquet.read_bytes()

    with pytest.raises(SystemExit, match="Count check failed"):
        ingest_bpi2017.main()

    assert existing_parquet.read_bytes() == previous_contents
    assert list(existing_parquet.parent.iterdir()) == [existing_parquet]


def test_batch_publishes_reconciled_snapshot(tmp_path, monkeypatch):
    stage_sample_log(tmp_path, compressed=True)
    destination = tmp_path / "snapshots" / "curated-v1"
    monkeypatch.setenv("WORKFLOWIQ_RESOURCE_KEY_HEX", "ab" * 32)
    monkeypatch.setattr(sys, "argv", [
        "run_bpi2017", "--raw-dir", str(tmp_path / "data/raw"), "--output", str(destination),
        "--scope", "test", "--key-version", "v1",
    ])

    run_bpi2017.main()

    assert {path.name for path in destination.iterdir()} == {
        "ingestion_report.json", "quality_report.json", "clean_events.parquet",
        "rejected_events.parquet", "case_summary.parquet", "prediction_events.parquet",
    }
    ingestion = json.loads((destination / "ingestion_report.json").read_text(encoding="utf-8"))
    quality_path = destination / "quality_report.json"
    quality = json.loads(quality_path.read_text(encoding="utf-8"))
    assert pq.read_metadata(destination / "clean_events.parquet").num_rows == 3
    assert pq.read_metadata(destination / "rejected_events.parquet").num_rows == 4
    assert pq.read_metadata(destination / "case_summary.parquet").num_rows == 2
    assert ingestion["event_rows"] == quality["source_events"] == 7
    assert ingestion["unique_case_ids"] == sum(quality["case_statuses"].values()) == 2
    assert list(destination.parent.iterdir()) == [destination]
    original_report = quality_path.read_bytes()

    with pytest.raises(SystemExit, match="1"):
        run_bpi2017.main()

    assert quality_path.read_bytes() == original_report


def test_batch_discards_snapshot_when_stage_totals_disagree(tmp_path, monkeypatch):
    stage_sample_log(tmp_path)
    destination = tmp_path / "snapshots" / "curated-v1"
    curate = run_bpi2017.curate

    def curate_with_mismatched_count(*args, **kwargs):
        quality = curate(*args, **kwargs)
        quality["source_events"] += 1
        return quality

    monkeypatch.setattr(run_bpi2017, "curate", curate_with_mismatched_count)
    with pytest.raises(ValueError, match="event counts differ"):
        run_bpi2017.run_batch(tmp_path / "data/raw", destination, key=b"a" * 32,
                              scope="test", key_version="v1")

    assert list(destination.parent.iterdir()) == []

