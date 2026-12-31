"""Build point-in-time supervised prefixes from a curated BPI 2017 snapshot."""

import argparse
from collections.abc import Iterator
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow as pa
import pyarrow.parquet as pq

from bigdata.quality.curate_events import CASE_SCHEMA, PREFIX_SCHEMA, TERMINALS

EVENT_COLUMNS = ("case_id", "event_index", "timestamp", "activity")
CASE_COLUMNS = (
    "case_id", "case_status", "is_completed", "terminal_activity",
    "terminal_timestamp", "terminal_event_index",
)
UTC_TIMESTAMP = pa.timestamp("us", tz="UTC")
OUTPUT_SCHEMA = pa.schema([
    pa.field("case_id", pa.string(), nullable=False),
    pa.field("event_index", pa.int32(), nullable=False),
    pa.field("observed_at", UTC_TIMESTAMP, nullable=False),
    pa.field("features", pa.struct([
        pa.field("last_activity", pa.string(), nullable=False),
        pa.field("prefix_length", pa.int32(), nullable=False),
        pa.field("elapsed_hours", pa.float64(), nullable=False),
        pa.field("last_gap_hours", pa.float64()),
    ]), nullable=False),
    pa.field("targets", pa.struct([
        pa.field("next_activity", pa.string(), nullable=False),
        pa.field("next_activity_event_index", pa.int32(), nullable=False),
        pa.field("next_activity_observed_at", UTC_TIMESTAMP, nullable=False),
        pa.field("remaining_tat_hours", pa.float64()),
        pa.field("remaining_tat_event_index", pa.int32()),
        pa.field("remaining_tat_observed_at", UTC_TIMESTAMP),
    ]), nullable=False),
])
BATCH_SIZE = 8192


def _read_projection(path: Path, columns: tuple[str, ...], schema: pa.Schema) -> pa.Table:
    parquet = pq.ParquetFile(path)
    for name in columns:
        if name not in parquet.schema_arrow.names or (
            parquet.schema_arrow.field(name).type != schema.field(name).type
        ):
            raise ValueError(f"{path.name}: invalid or missing column {name}")
    return parquet.read(columns=list(columns))


def _read_cases(snapshot: Path) -> dict[str, dict]:
    table = _read_projection(snapshot / "case_summary.parquet", CASE_COLUMNS, CASE_SCHEMA)
    cases = {}
    for row in table.to_pylist():
        case_id = row["case_id"]
        if not case_id or case_id in cases:
            raise ValueError("Case summary contains a missing or duplicate case ID.")
        status = row["case_status"]
        if status not in {"open", "ambiguous", *TERMINALS.values()}:
            raise ValueError("Case summary contains an unknown status.")
        if row["is_completed"] is not (status in TERMINALS.values()):
            raise ValueError("Case status and completion flag disagree.")
        cases[case_id] = row
    return cases


def _case_prefixes(events: list[dict], case: dict) -> Iterator[dict]:
    start = events[0]
    if start["activity"] != "A_Create Application":
        raise ValueError("A prediction trace must start with application creation.")
    terminal = events[-1] if case["is_completed"] else None
    if terminal is not None and (
        len(events) < 2
        or TERMINALS.get(terminal["activity"]) != case["case_status"]
        or terminal["activity"] != case["terminal_activity"]
        or terminal["event_index"] != case["terminal_event_index"]
        or terminal["timestamp"] != case["terminal_timestamp"]
    ):
        raise ValueError("Prediction trace does not end at its verified decision.")

    previous_time = None
    for position, event in enumerate(events):
        observed_at = event["timestamp"]
        activity = event["activity"]
        if (
            event["event_index"] != position or observed_at is None or not activity
            or (previous_time is not None and observed_at < previous_time)
            or (position > 0 and activity == "A_Create Application")
            or (activity in TERMINALS and event is not terminal)
        ):
            raise ValueError("Invalid event order or activity in the prediction trace.")

        # A completed endpoint needs no prediction. An open trace's last observed
        # event has no known next activity and no verified remaining-time target.
        if position + 1 == len(events):
            break

        following = events[position + 1]
        yield {
            "case_id": case["case_id"],
            "event_index": position,
            "observed_at": observed_at,
            "features": {
                "last_activity": activity,
                "prefix_length": position + 1,
                "elapsed_hours": (observed_at - start["timestamp"]).total_seconds() / 3600,
                "last_gap_hours": (
                    (observed_at - previous_time).total_seconds() / 3600
                    if previous_time is not None else None
                ),
            },
            "targets": {
                "next_activity": following["activity"],
                "next_activity_event_index": following["event_index"],
                "next_activity_observed_at": following["timestamp"],
                "remaining_tat_hours": (
                    (terminal["timestamp"] - observed_at).total_seconds() / 3600
                    if terminal is not None else None
                ),
                "remaining_tat_event_index": terminal["event_index"] if terminal else None,
                "remaining_tat_observed_at": terminal["timestamp"] if terminal else None,
            },
        }
        previous_time = observed_at


def _iter_prefixes(snapshot: Path) -> Iterator[dict]:
    cases = _read_cases(snapshot)
    events = _read_projection(snapshot / "prediction_events.parquet", EVENT_COLUMNS, PREFIX_SCHEMA)
    events = events.sort_by([("case_id", "ascending"), ("event_index", "ascending")])
    batches = events.to_batches(max_chunksize=BATCH_SIZE)
    rows = (row for batch in batches for row in batch.to_pylist())
    for case_id, group in groupby(rows, key=itemgetter("case_id")):
        case = cases.pop(case_id, None)
        if case is None:
            raise ValueError("Prediction events contain a case absent from the case summary.")
        if case["case_status"] == "ambiguous":
            continue
        yield from _case_prefixes(list(group), case)
    if any(case["case_status"] != "ambiguous" for case in cases.values()):
        raise ValueError("An eligible case is missing its prediction events.")


def build_prefixes(snapshot: Path, output: Path) -> int:
    """Publish a new directory containing prefixes.parquet and return its row count."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".prediction-prefixes-", dir=output.parent) as temporary:
        staging = Path(temporary) / "prefixes"
        staging.mkdir()
        count = 0
        batch = []
        with pq.ParquetWriter(staging / "prefixes.parquet", OUTPUT_SCHEMA) as writer:
            for prefix in _iter_prefixes(snapshot):
                batch.append(prefix)
                if len(batch) == BATCH_SIZE:
                    writer.write_table(pa.Table.from_pylist(batch, schema=OUTPUT_SCHEMA))
                    count += len(batch)
                    batch.clear()
            if batch:
                writer.write_table(pa.Table.from_pylist(batch, schema=OUTPUT_SCHEMA))
                count += len(batch)
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"Output already exists: {output}")
        staging.rename(output)
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True, help="Curated snapshot directory")
    parser.add_argument("--output", type=Path, required=True, help="New local output directory")
    args = parser.parse_args()
    try:
        count = build_prefixes(args.snapshot, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Prefix generation failed: {exc}\n")
    print(f"Published {count:,} prefixes to {args.output / 'prefixes.parquet'}")


if __name__ == "__main__":
    main()
