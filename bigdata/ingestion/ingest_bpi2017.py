"""Build and verify data/processed/events.parquet from the BPI 2017 XES log."""

import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

import pm4py
import pyarrow as pa
import pyarrow.parquet as pq

EVENT_SCHEMA = pa.schema([
    ("event_id", pa.string()),
    ("case_id", pa.string()),
    ("activity", pa.string()),
    ("timestamp", pa.timestamp("us", tz="UTC")),
    ("source_order", pa.int32()),
    ("event_index", pa.int32()),
    ("resource", pa.string()),
    ("resource_id", pa.string()),
    ("lifecycle_transition", pa.string()),
    ("lifecycle", pa.string()),
    ("source_event_id", pa.string()),
    ("event_origin", pa.string()),
    ("action", pa.string()),
    ("application_type", pa.string()),
    ("loan_goal", pa.string()),
    ("requested_amount", pa.float64()),
    ("offer_id", pa.string()),
    ("offered_amount", pa.float64()),
    ("first_withdrawal_amount", pa.float64()),
    ("monthly_cost", pa.float64()),
    ("number_of_terms", pa.int64()),
    ("credit_score", pa.int64()),
    ("selected", pa.bool_()),
    ("accepted", pa.bool_()),
    ("suspected_duplicate", pa.bool_()),
])
PAYLOAD_FIELDS = tuple(
    field for field in EVENT_SCHEMA.names
    if field not in {
        "event_id", "source_event_id", "source_order", "event_index", "suspected_duplicate",
        "resource_id", "lifecycle",
    }
)
BATCH_SIZE = 50_000


def text_or_none(value):
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def utc_timestamp(value):
    try:
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if not isinstance(value, datetime):
            return None
        if value.utcoffset() is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def event_rows(application, case_id):
    attributes = application.attributes
    for source_order, event in enumerate(application):
        resource = text_or_none(event.get("org:resource"))
        lifecycle = text_or_none(event.get("lifecycle:transition"))
        yield {
            # The final colon separates the original event position, even if the ID has colons.
            "event_id": f"bpi2017:{case_id}:{source_order}" if case_id is not None else None,
            "case_id": case_id,
            "activity": text_or_none(event.get("concept:name")),
            "timestamp": utc_timestamp(event.get("time:timestamp")),
            "source_order": source_order,
            "resource": resource,
            "resource_id": resource,
            "lifecycle_transition": lifecycle,
            "lifecycle": lifecycle,
            "source_event_id": text_or_none(event.get("EventID")),
            "event_origin": event.get("EventOrigin"),
            "action": event.get("Action"),
            "application_type": attributes.get("ApplicationType"),
            "loan_goal": attributes.get("LoanGoal"),
            "requested_amount": attributes.get("RequestedAmount"),
            "offer_id": text_or_none(event.get("OfferID")),
            "offered_amount": event.get("OfferedAmount"),
            "first_withdrawal_amount": event.get("FirstWithdrawalAmount"),
            "monthly_cost": event.get("MonthlyCost"),
            "number_of_terms": event.get("NumberOfTerms"),
            "credit_score": event.get("CreditScore"),
            "selected": event.get("Selected"),
            "accepted": event.get("Accepted"),
        }


def write_events(log, path):
    counts = Counter(dict.fromkeys([
        "empty_traces", "missing_case_id_traces", "repeated_case_id_traces", "event_rows",
        "missing_case_ids", "missing_activities", "missing_or_invalid_timestamps",
        "repeated_source_event_ids", "repeated_payloads", "suspected_duplicate_rows",
        "rows_with_offer_id",
    ], 0))
    trace_ids = set()
    case_ids = set()
    source_event_ids = set()
    earliest = latest = None
    batch = []

    with pq.ParquetWriter(path, EVENT_SCHEMA, compression="zstd") as writer:
        for application in log:
            case_id = text_or_none(application.attributes.get("concept:name"))
            if case_id is None:
                counts["missing_case_id_traces"] += 1
            else:
                counts["repeated_case_id_traces"] += case_id in trace_ids
                trace_ids.add(case_id)
            if len(application) == 0:
                counts["empty_traces"] += 1
            elif case_id is not None:
                case_ids.add(case_id)

            rows = list(event_rows(application, case_id))
            payloads = set()
            for row in rows:
                timestamp = row["timestamp"]
                counts["missing_case_ids"] += case_id is None
                counts["missing_activities"] += row["activity"] is None
                counts["missing_or_invalid_timestamps"] += timestamp is None
                counts["rows_with_offer_id"] += row["offer_id"] is not None
                if timestamp is not None:
                    earliest = timestamp if earliest is None else min(earliest, timestamp)
                    latest = timestamp if latest is None else max(latest, timestamp)

                source_id = row["source_event_id"]
                repeated_id = source_id in source_event_ids
                if source_id is not None:
                    source_event_ids.add(source_id)
                payload = tuple(row[field] for field in PAYLOAD_FIELDS)
                repeated_payload = payload in payloads
                payloads.add(payload)
                row["suspected_duplicate"] = repeated_id or repeated_payload
                counts["repeated_source_event_ids"] += repeated_id
                counts["repeated_payloads"] += repeated_payload
                counts["suspected_duplicate_rows"] += row["suspected_duplicate"]

            rows.sort(key=lambda row: (row["timestamp"] is None, row["timestamp"], row["source_order"]))
            for index, row in enumerate(rows):
                row["event_index"] = index
            counts["event_rows"] += len(rows)
            batch.extend(rows)
            if len(batch) >= BATCH_SIZE:
                writer.write_table(pa.Table.from_pylist(batch, schema=EVENT_SCHEMA))
                batch.clear()

        if batch:
            writer.write_table(pa.Table.from_pylist(batch, schema=EVENT_SCHEMA))

    return {
        **counts,
        "unique_case_ids": len(case_ids),
        "earliest_timestamp_utc": earliest.isoformat() if earliest is not None else None,
        "latest_timestamp_utc": latest.isoformat() if latest is not None else None,
    }


def verify_parquet(path, expected_cases, expected_events):
    case_ids = set()
    event_count = 0
    with pq.ParquetFile(path) as parquet:
        if not parquet.schema_arrow.equals(EVENT_SCHEMA):
            raise ValueError("Parquet schema differs from the event schema.")
        for batch in parquet.iter_batches(columns=["case_id"]):
            case_ids.update(batch.column(0).to_pylist())
            event_count += batch.num_rows
    case_ids.discard(None)
    if len(case_ids) != expected_cases or event_count != expected_events:
        raise ValueError(
            f"Parquet readback has {len(case_ids):,} cases and {event_count:,} events. "
            f"Expected {expected_cases:,} cases and {expected_events:,} events."
        )


def main():
    raw_dir = Path("data/raw")
    metadata = ET.parse(raw_dir / "DATA.xml")
    expected_cases = int(metadata.findtext(".//number_of_traces"))
    expected_events = int(metadata.findtext(".//number_of_events"))
    xes_path = raw_dir / "BPI Challenge 2017.xes.gz"
    if not xes_path.is_file():
        xes_path = xes_path.with_suffix("")
    if not xes_path.is_file():
        raise SystemExit("Place BPI Challenge 2017.xes.gz or BPI Challenge 2017.xes in data/raw/.")

    print(f"Reading {xes_path} with PM4Py.", flush=True)
    log = pm4py.read_xes(
        str(xes_path),
        variant="iterparse",
        return_legacy_log_object=True,
        timestamp_sort=False,
        show_progress_bar=False,
    )
    trace_count = len(log)
    source_event_count = sum(len(application) for application in log)
    print("Sorting events, checking data quality, and writing Parquet.", flush=True)

    output = Path("data/processed/events.parquet")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".bpi2017-") as temp_dir:
        temporary_output = Path(temp_dir) / output.name
        audit = write_events(log, temporary_output)
        del log
        differences = {
            "source_traces_minus_expected": trace_count - expected_cases,
            "source_events_minus_expected": source_event_count - expected_events,
            "row_cases_minus_expected": audit["unique_case_ids"] - expected_cases,
            "rows_minus_source_events": audit["event_rows"] - source_event_count,
        }
        print(json.dumps({
            "expected_cases": expected_cases,
            "expected_events": expected_events,
            "source_traces": trace_count,
            "source_events": source_event_count,
            **audit,
            "count_differences": differences,
        }, indent=2), flush=True)

        if any(differences.values()):
            raise SystemExit(
                "Count check failed. Compare the source counts with DATA.xml and review the "
                "empty, missing-ID, and repeated-ID trace counts above."
            )
        verify_parquet(temporary_output, audit["unique_case_ids"], audit["event_rows"])
        temporary_output.replace(output)
    print(f"Verified {output} against the event schema and DATA.xml counts.")


if __name__ == "__main__":
    main()
