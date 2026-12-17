import json
from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from bigdata.ingestion.ingest_bpi2017 import EVENT_SCHEMA
from bigdata.quality.curate_events import PREFIX_COLUMNS, curate, pseudonym


def test_curated_snapshot(tmp_path):
    def row(case, index, activity, source_id, **kwargs):
        return {
            "case_id": case, "event_id": f"{case}:{index}",
            "source_event_id": source_id, "activity": activity,
            "source_order": index, "event_index": index,
            "timestamp": datetime(2016, 1, 1, tzinfo=UTC) + timedelta(hours=index),
            "resource": "User_1", "resource_id": "User_1",
            "suspected_duplicate": False, **kwargs,
        }

    rows = [
        row("a", 0, "A_Create Application", "a0"),
        row("a", 1, "O_Create Offer", "Offer_1", accepted=True),
        row("a", 2, "O_Created", "a2", offer_id="Offer_1"),
        row("a", 3, "A_Pending", "a3"),
        row("a", 4, "W_Validate application", "a4"),
        row("b", 0, "A_Create Application", "b0"),
        row("b", 1, "O_Create Offer", "Offer_2"),
        row("b", 2, "O_Refused", "b2", offer_id="Offer_2"),
        row("c", 0, "A_Create Application", "c0"),
        row("c", 1, "A_Denied", "c1"),
        row("c", 2, "A_Denied", "c2"),
        row("d", 0, "A_Create Application", "d0"),
        row("d", 1, "A_Cancelled", "d1", timestamp=None),
        row("e", 0, "A_Create Application", "conflict"),
        row("f", 0, "A_Create Application", "conflict"),
        row("g", 0, "A_Create Application", "g0"),
        row("g", 1, "A_Submitted", "g1"),
        row("g", 2, "A_Submitted", "g2", suspected_duplicate=True),
    ]
    source = tmp_path / "raw.parquet"
    pq.write_table(pa.Table.from_pylist(rows, schema=EVENT_SCHEMA), source)
    target = tmp_path / "curated"
    key = b"a" * 32
    report = curate(source, target, key=key, scope="test", key_version="1")
    assert report["source_events"] == len(rows)
    assert report["rejected_events"] == 3
    assert report["clean_events"] == len(rows) - 3
    assert report["offer_creations_matched"] == report["offer_creations_unmatched"] == 1
    assert report["suspected_duplicates_retained"] == 1
    assert report["cases_with_multiple_terminal_events"] == 1

    clean = pq.read_table(target / "clean_events.parquet")
    assert "resource" not in clean.column_names
    assert not clean.schema.field("case_id").nullable
    assert set(clean["resource_id"].to_pylist()) == {pseudonym("User_1", key, "test")}
    assert clean.to_pylist()[1]["resolved_offer_id"] == "Offer_1"
    prefix = pq.read_table(target / "prediction_events.parquet")
    assert prefix.column_names == list(PREFIX_COLUMNS)
    assert [r["event_index"] for r in prefix.to_pylist() if r["case_id"] == "a"] == [0, 1, 2, 3]
    assert "c" not in prefix["case_id"].to_pylist()
    assert "accepted" not in PREFIX_COLUMNS and "resolved_offer_id" not in PREFIX_COLUMNS
    summary = {r["case_id"]: r for r in pq.read_table(
        target / "case_summary.parquet").to_pylist()}
    assert summary["a"]["tat_hours"] == 3
    assert summary["a"]["is_completed"]
    assert summary["a"]["post_terminal_event_count"] == 1
    assert summary["b"]["case_status"] == "open"
    assert summary["c"]["case_status"] == "ambiguous"
    assert summary["d"]["tat_hours"] is None
    assert summary["e"]["case_status"] == "ambiguous"
    assert summary["g"]["event_count"] == 3
    assert json.loads((target / "quality_report.json").read_text()) == report
    with pytest.raises(FileExistsError):
        curate(source, target, key=key, scope="test", key_version="1")


def test_resource_scope_separation():
    key = b"a" * 32
    assert pseudonym(None, key, "a") is None
    assert pseudonym("001", key, "a") != pseudonym("001", key, "b")
    assert pseudonym("001", key, "a") != pseudonym("002", key, "a")
