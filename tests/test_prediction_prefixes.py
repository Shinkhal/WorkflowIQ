from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from aiml.features.prediction_prefixes import OUTPUT_SCHEMA, build_prefixes
from bigdata.quality.curate_events import CASE_SCHEMA, PREFIX_SCHEMA

START = datetime(2016, 1, 1, tzinfo=UTC)


def event(case_id, index, activity, hour):
    return {
        "case_id": case_id, "event_index": index, "activity": activity,
        "timestamp": START + timedelta(hours=hour),
    }


def completed(case_id, terminal):
    return {
        "case_id": case_id, "case_status": "pending", "is_completed": True,
        "terminal_activity": terminal["activity"], "terminal_timestamp": terminal["timestamp"],
        "terminal_event_index": terminal["event_index"],
    }


def write_snapshot(path, cases, events):
    path.mkdir()
    pq.write_table(pa.Table.from_pylist(cases, schema=CASE_SCHEMA), path / "case_summary.parquet")
    pq.write_table(
        pa.Table.from_pylist(events, schema=PREFIX_SCHEMA), path / "prediction_events.parquet",
    )


def test_completed_and_open_prefixes_respect_observation_boundaries(tmp_path):
    create = event("completed", 0, "A_Create Application", 0)
    review = event("completed", 1, "W_Validate application", 0)
    terminal = event("completed", 2, "A_Pending", 2)
    open_create = event("open", 0, "A_Create Application", 0)
    open_review = event("open", 1, "A_Complete", 5)
    snapshot = tmp_path / "snapshot"
    write_snapshot(snapshot, [
        completed("completed", terminal),
        {"case_id": "open", "case_status": "open", "is_completed": False},
        {"case_id": "ambiguous", "case_status": "ambiguous", "is_completed": False},
    ], [
        terminal, open_review, review, open_create, create,
        event("ambiguous", 0, "A_Create Application", 0),
        event("ambiguous", 1, "A_Complete", 1),
    ])

    output = tmp_path / "output"
    assert build_prefixes(snapshot, output) == 3
    table = pq.read_table(output / "prefixes.parquet")
    assert table.schema == OUTPUT_SCHEMA
    first, second, open_row = table.to_pylist()
    assert first == {
        "case_id": "completed", "event_index": 0, "observed_at": START,
        "features": {
            "last_activity": create["activity"], "prefix_length": 1,
            "elapsed_hours": 0, "last_gap_hours": None,
        },
        "targets": {
            "next_activity": review["activity"], "next_activity_event_index": 1,
            "next_activity_observed_at": START,
            "remaining_tat_hours": 2, "remaining_tat_event_index": 2,
            "remaining_tat_observed_at": terminal["timestamp"],
        },
    }
    assert second["event_index"] == 1
    assert second["features"]["prefix_length"] == 2
    assert second["features"]["last_gap_hours"] == 0
    assert second["targets"]["next_activity"] == "A_Pending"
    assert open_row["case_id"] == "open"
    assert open_row["targets"] == {
        "next_activity": "A_Complete", "next_activity_event_index": 1,
        "next_activity_observed_at": open_review["timestamp"],
        "remaining_tat_hours": None, "remaining_tat_event_index": None,
        "remaining_tat_observed_at": None,
    }


def test_future_events_can_change_targets_but_not_observed_features(tmp_path):
    create = event("case", 0, "A_Create Application", 0)
    observed = event("case", 1, "A_Complete", 1)
    earlier = event("case", 2, "A_Pending", 2)
    later = event("case", 3, "A_Pending", 6)
    extra = event("case", 2, "W_Validate application", 3)

    rows = []
    for name, trace in (("short", [create, observed, earlier]),
                        ("long", [create, observed, extra, later])):
        snapshot = tmp_path / name
        output = tmp_path / f"{name}-output"
        write_snapshot(snapshot, [completed("case", trace[-1])], trace)
        build_prefixes(snapshot, output)
        rows.append(pq.read_table(output / "prefixes.parquet").to_pylist()[1])

    short, long = rows
    assert short["features"] == long["features"] == {
        "last_activity": "A_Complete", "prefix_length": 2,
        "elapsed_hours": 1, "last_gap_hours": 1,
    }
    assert short["targets"]["remaining_tat_hours"] == 1
    assert long["targets"]["remaining_tat_hours"] == 5
    assert short["targets"]["next_activity"] != long["targets"]["next_activity"]


def test_post_decision_event_rejects_bundle_without_publishing(tmp_path):
    create = event("case", 0, "A_Create Application", 0)
    terminal = event("case", 1, "A_Pending", 2)
    future = event("case", 2, "W_Validate application", 2)
    write_snapshot(
        tmp_path / "snapshot", [completed("case", terminal)], [create, terminal, future],
    )
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="verified decision"):
        build_prefixes(tmp_path / "snapshot", output)
    assert not output.exists()


def test_rejected_only_cases_and_single_open_event_produce_empty_output(tmp_path):
    write_snapshot(tmp_path / "snapshot", [
        {"case_id": "open", "case_status": "open", "is_completed": False},
        {"case_id": "rejected", "case_status": "ambiguous", "is_completed": False},
    ], [event("open", 0, "A_Create Application", 0)])
    output = tmp_path / "output"
    assert build_prefixes(tmp_path / "snapshot", output) == 0
    assert pq.read_table(output / "prefixes.parquet").num_rows == 0
    with pytest.raises(FileExistsError):
        build_prefixes(tmp_path / "snapshot", output)
