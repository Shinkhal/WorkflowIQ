"""Create a versioned, restricted analytical snapshot from the raw BPI export."""

import argparse
import hashlib
import hmac
import json
import os
from collections import Counter
from contextlib import ExitStack
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from bigdata.ingestion.ingest_bpi2017 import EVENT_SCHEMA

REQUIRED = ("event_id", "case_id", "activity", "timestamp", "source_order",
            "event_index", "suspected_duplicate")
TERMINALS = {"A_Pending": "pending", "A_Denied": "denied", "A_Cancelled": "cancelled"}
# Conservative sequence contract: fields outside this set are unavailable to predictors
# until their observation-time provenance has been established.
PREFIX_COLUMNS = ("case_id", "event_index", "activity", "timestamp", "lifecycle",
                  "event_origin", "action", "resource_id")
CLEAN_SCHEMA = pa.schema([
    pa.field(f.name, f.type, nullable=f.name not in REQUIRED)
    for f in EVENT_SCHEMA if f.name != "resource"
] + [pa.field("resolved_offer_id", pa.string())])
REJECT_SCHEMA = pa.schema([
    pa.field(f.name, f.type) for f in EVENT_SCHEMA
] + [pa.field("rejection_reasons", pa.list_(pa.string()), nullable=False)])
PREFIX_SCHEMA = pa.schema([CLEAN_SCHEMA.field(name) for name in PREFIX_COLUMNS])
CASE_SCHEMA = pa.schema([
    ("case_id", pa.string()), ("start_timestamp", pa.timestamp("us", tz="UTC")),
    ("terminal_timestamp", pa.timestamp("us", tz="UTC")),
    ("last_observed_timestamp", pa.timestamp("us", tz="UTC")),
    ("terminal_activity", pa.string()), ("terminal_event_index", pa.int32()),
    ("case_status", pa.string()), ("event_count", pa.int64()),
    ("rejected_event_count", pa.int64()), ("post_terminal_event_count", pa.int64()),
    ("offer_count", pa.int64()), ("resource_count", pa.int64()),
    ("tat_hours", pa.float64()), ("is_completed", pa.bool_()),
])


def pseudonym(label, key, scope):
    if label is None:
        return None
    return hmac.new(key, (scope + "\0" + label).encode(), hashlib.sha256).hexdigest()


def rows_from(path):
    with pq.ParquetFile(path) as file:
        for batch in file.iter_batches():
            yield from batch.to_pylist()


def duplicate_ids(path):
    counts = {name: Counter() for name in ("event_id", "source_event_id")}
    with pq.ParquetFile(path) as file:
        for batch in file.iter_batches(columns=list(counts)):
            for i, name in enumerate(counts):
                counts[name].update(value for value in batch.column(i).to_pylist() if value)
    return {name: {key for key, count in counter.items() if count > 1}
            for name, counter in counts.items()}


def rejection_reasons(row, duplicates):
    reasons = []
    for name in REQUIRED:
        if row[name] is None or (isinstance(row[name], str) and not row[name].strip()):
            reasons.append("missing_" + name)
    for name in ("source_order", "event_index"):
        if row[name] is not None and row[name] < 0:
            reasons.append("negative_" + name)
    for name in duplicates:
        if row[name] in duplicates[name]:
            # Both copies are quarantined: source IDs may conflict, not merely repeat.
            reasons.append("nonunique_" + name)
    if row["resource"] != row["resource_id"] or row["lifecycle"] != row["lifecycle_transition"]:
        reasons.append("alias_mismatch")
    return reasons


def resolve_offers(rows, audit):
    # A creation row's EventID is an offer key only when uniquely corroborated by
    # a later observed O_Created row in the SAME case. This is retrospective only.
    created = Counter(r["source_event_id"] for r in rows
                      if r["activity"] == "O_Create Offer" and r["source_event_id"])
    later = {}
    for r in rows:
        if r["activity"] == "O_Created" and r["offer_id"]:
            later.setdefault(r["offer_id"], []).append(r["event_index"])
    for row in rows:
        row["resolved_offer_id"] = row["offer_id"]
        if row["activity"] != "O_Create Offer":
            continue
        key = row["source_event_id"]
        valid = (key and created[key] == 1 and len(later.get(key, [])) == 1
                 and later[key][0] > row["event_index"]
                 and row["offer_id"] in (None, key))
        row["resolved_offer_id"] = key if valid else None
        audit["offer_creations_matched" if valid else "offer_creations_unmatched"] += 1


def summarize(case_id, rows, rejected_count):
    starts = [r for r in rows if r["activity"] == "A_Create Application"]
    terminal = [r for r in rows if r["activity"] in TERMINALS]
    # One observed start and ONE terminal event are required for duration labels.
    start = starts[0] if len(starts) == 1 and starts[0]["event_index"] == 0 else None
    end = terminal[0] if len(terminal) == 1 else None
    valid = bool(start and end and start["event_index"] < end["event_index"]
                 and not rejected_count)
    if valid and any(r["activity"].startswith("A_") for r in rows
                     if r["event_index"] > end["event_index"]):
        valid = False
    status = (TERMINALS[end["activity"]] if valid else
              "open" if start and not terminal and not rejected_count else "ambiguous")
    return {
        "case_id": case_id,
        "start_timestamp": start["timestamp"] if start else None,
        "terminal_timestamp": end["timestamp"] if valid else None,
        "last_observed_timestamp": rows[-1]["timestamp"] if rows else None,
        "terminal_activity": end["activity"] if valid else None,
        "terminal_event_index": end["event_index"] if valid else None,
        "case_status": status,
        "event_count": len(rows), "rejected_event_count": rejected_count,
        "post_terminal_event_count": sum(r["event_index"] > end["event_index"] for r in rows)
        if end else 0,
        "offer_count": len({r["resolved_offer_id"] for r in rows if r["resolved_offer_id"]}),
        "resource_count": len({r["resource_id"] for r in rows if r["resource_id"]}),
        "tat_hours": (end["timestamp"] - start["timestamp"]).total_seconds() / 3600
        if valid else None,
        "is_completed": valid,
    }


def curate(source, destination, *, key, scope, key_version):
    if len(key) < 32 or not scope or not key_version or not scope.isprintable():
        raise ValueError("Require >=32 key bytes, printable scope and nonempty key version")
    if destination.exists():
        raise FileExistsError("Use a new snapshot directory; existing snapshots are immutable")
    if not pq.read_schema(source).equals(EVENT_SCHEMA):
        raise ValueError("Expected the v1 ingestion schema")
    duplicates = duplicate_ids(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    audit = Counter(source_events=0, clean_events=0, rejected_events=0, prediction_events=0)
    activities, lifecycle, first, last = Counter(), Counter(), Counter(), Counter()
    statuses, reasons = Counter(), Counter()
    seen_cases = set()
    schemas = {"clean_events": CLEAN_SCHEMA, "rejected_events": REJECT_SCHEMA,
               "case_summary": CASE_SCHEMA, "prediction_events": PREFIX_SCHEMA}
    with TemporaryDirectory(dir=destination.parent) as work:
        work = Path(work)
        with ExitStack() as stack:
            writers = {name: stack.enter_context(pq.ParquetWriter(
                work / (name + ".parquet"), schema, compression="zstd"
            )) for name, schema in schemas.items()}
            buffers = {name: [] for name in schemas}

            def append(name, rows):
                buffers[name].extend(rows)
                if len(buffers[name]) >= 10_000:
                    flush(name)

            def flush(name):
                if buffers[name]:
                    writers[name].write_table(pa.Table.from_pylist(
                        buffers[name], schema=schemas[name]))
                    buffers[name].clear()

            for case_id, group in groupby(rows_from(source), key=lambda r: r["case_id"]):
                identified = bool(case_id and case_id.strip())
                if identified and case_id in seen_cases:
                    raise ValueError("Input must keep each case contiguous")
                if identified:
                    seen_cases.add(case_id)
                raw = list(group)
                audit["source_events"] += len(raw)
                clean, rejected = [], []
                for row in raw:
                    why = rejection_reasons(row, duplicates)
                    if why:
                        reasons.update(why)
                        rejected.append({**row, "rejection_reasons": why})
                    else:
                        clean.append(row)
                clean.sort(key=lambda r: (r["timestamp"], r["source_order"]))
                # Existing event indices must agree with timestamp/source ordering.
                indices = [r["event_index"] for r in clean]
                if indices != sorted(set(indices)):
                    raise ValueError("Conflicting event order; regenerate the ingestion export")
                resolve_offers(clean, audit)
                for row in clean:
                    row["resource_id"] = pseudonym(row.pop("resource"), key, scope)
                    activities[row["activity"]] += 1
                    lifecycle[row["lifecycle"] or "<missing>"] += 1
                    audit["suspected_duplicates_retained"] += row["suspected_duplicate"]
                audit["clean_events"] += len(clean)
                audit["rejected_events"] += len(rejected)
                append("clean_events", clean)
                append("rejected_events", rejected)
                if identified:
                    summary = summarize(case_id, clean, len(rejected))
                    statuses[summary["case_status"]] += 1
                    audit["cases_with_post_terminal_events"] += (
                        summary["post_terminal_event_count"] > 0)
                    audit["cases_with_multiple_terminal_events"] += sum(
                        r["activity"] in TERMINALS for r in clean) > 1
                    append("case_summary", [summary])
                    if summary["case_status"] != "ambiguous":
                        cutoff = summary["terminal_event_index"]
                        observed = [r for r in clean if cutoff is None
                                    or r["event_index"] <= cutoff]
                        append("prediction_events", observed)
                        audit["prediction_events"] += len(observed)
                    if clean:
                        first[clean[0]["activity"]] += 1
                        last[clean[-1]["activity"]] += 1
            for name in schemas:
                flush(name)
        report = {
            "schema_version": "curated-v1", "resource_scope": scope,
            "resource_key_version": key_version, **audit,
            "case_statuses": dict(statuses), "rejection_reasons": dict(reasons),
            "activity_counts": dict(activities), "lifecycle_counts": dict(lifecycle),
            "first_activity_counts": dict(first), "last_activity_counts": dict(last),
        }
        for name, schema in schemas.items():
            expected = sum(statuses.values()) if name == "case_summary" else audit[name]
            with pq.ParquetFile(work / (name + ".parquet")) as parquet:
                if not parquet.schema_arrow.equals(schema):
                    raise ValueError(f"Readback schema mismatch: {name}")
                if parquet.metadata.num_rows != expected:
                    raise ValueError(f"Readback count mismatch: {name}")
        if audit["source_events"] != audit["clean_events"] + audit["rejected_events"]:
            raise ValueError("Event count reconciliation failed")
        (work / "quality_report.json").write_text(json.dumps(report, indent=2) + "\n")
        work.rename(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/processed/events.parquet"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--key-version", required=True)
    args = parser.parse_args()
    key = bytes.fromhex(os.environ["WORKFLOWIQ_RESOURCE_KEY_HEX"])
    print(json.dumps(curate(args.source, args.output, key=key, scope=args.scope,
                            key_version=args.key_version), indent=2))


if __name__ == "__main__":
    main()
