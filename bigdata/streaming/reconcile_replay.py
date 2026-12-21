"""Compare a committed replay Parquet sink with a bounded batch reference."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

from bigdata.quality.curate_events import CLEAN_SCHEMA
from bigdata.quality.validate_snapshot import query_counts

REPLAY_COLUMNS = (
    "event_id", "case_id", "event_index", "source_order", "activity", "timestamp",
    "lifecycle", "event_origin", "action", "resource_id",
)
REPLAY_SQL = Path(__file__).with_name("replay_checks.sql")


def committed_files(received: Path) -> list[Path]:
    if received.is_file():
        return [received]
    files = [path for path in received.rglob("*.parquet") if path.is_file()
             and all(not part.startswith(("_", ".")) for part in path.relative_to(received).parts)]
    if not files:
        raise ValueError("Provide a committed replay Parquet file or directory with data parts.")
    return sorted(files)


def timestamp_arg(value: str) -> datetime:
    try:
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() is not None:
            return timestamp.astimezone(UTC)
    except (ValueError, OverflowError):
        pass
    raise argparse.ArgumentTypeError("Use an ISO 8601 timestamp with an offset, such as 2016-01-01T00:00:00Z.")


def reconcile_replay(snapshot: Path, received: Path, start: datetime, end: datetime) -> dict:
    if start.utcoffset() is None or end.utcoffset() is None or end <= start:
        raise ValueError("Replay requires an increasing time window with explicit UTC offsets.")
    files = committed_files(received)
    for path in files:
        schema = pq.read_schema(path)
        for name in REPLAY_COLUMNS:
            if name not in schema.names or schema.field(name).type != CLEAN_SCHEMA.field(name).type:
                raise ValueError(f"Replay Parquet column missing or has the wrong type: {name}")

    select_columns = ", ".join(f'"{name}"' for name in REPLAY_COLUMNS)
    with duckdb.connect(config={"threads": 2}) as connection:
        connection.read_parquet(
            str(snapshot / "clean_events.parquet"), hive_partitioning=False,
        ).project(select_columns).create_view("batch_events")
        # Read only the public contract projection even if the sink adds offsets or ingestion time.
        connection.read_parquet(
            [str(path) for path in files], hive_partitioning=False, union_by_name=True,
        ).project(select_columns).create_view("received_events")
        counts = query_counts(connection, REPLAY_SQL.read_text(encoding="utf-8"), [start, end])

    violations = ("invalid_received_rows", "out_of_window_rows", "missing_ids", "unexpected_ids",
                  "conflicting_ids", "mismatched_payloads", "invalid_reference_ids")
    return {"start_utc": start.astimezone(UTC).isoformat(), "end_utc": end.astimezone(UTC).isoformat(),
            **counts, "passed": not any(counts[name] for name in violations)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--received", type=Path, required=True)
    parser.add_argument("--start", type=timestamp_arg, required=True)
    parser.add_argument("--end", type=timestamp_arg, required=True)
    args = parser.parse_args()
    try:
        report = reconcile_replay(args.snapshot, args.received, args.start, args.end)
    except duckdb.Error:
        parser.exit(1, "Replay reconciliation failed while reading Parquet or running SQL.\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Replay reconciliation failed: {exc}\n")
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
