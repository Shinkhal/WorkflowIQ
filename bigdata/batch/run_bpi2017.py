"""Run the offline BPI 2017 batch and publish one verified curated snapshot."""

import argparse
import json
import os
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError

from bigdata.ingestion.ingest_bpi2017 import ExpectedCounts, ingest
from bigdata.quality.curate_events import curate


def verify_for_review(snapshot: Path, staging: Path):
    try:
        import duckdb
    except ModuleNotFoundError as exc:
        raise ValueError("Install requirements/bda2.txt to use --verify-sql.") from exc

    from bigdata.quality.validate_snapshot import validate_snapshot

    try:
        validation = validate_snapshot(snapshot, staging=staging)
    except duckdb.Error as exc:
        raise ValueError("Local SQL validation could not read or reconcile the snapshot.") from exc
    (snapshot / "validation_report.json").write_text(
        json.dumps(validation, indent=2) + "\n", encoding="utf-8",
    )


def run_batch(
    raw_dir: Path, output: Path, *, key: bytes, scope: str, key_version: str,
    expected: ExpectedCounts | None = None, verify_sql: bool = False,
) -> dict:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Snapshot already exists: {output}. Choose a new output directory.")
    if len(key) < 32 or not scope or not scope.isprintable() or not key_version:
        raise ValueError("Require at least 32 key bytes, a printable scope and a key version.")
    if verify_sql and find_spec("duckdb") is None:
        raise ValueError("Install requirements/bda2.txt to use --verify-sql.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".bpi2017-batch-") as temporary:
        work = Path(temporary)
        staged_events = work / "events.parquet"
        snapshot = work / "snapshot"
        ingestion = ingest(raw_dir, staged_events, expected=expected)
        quality = curate(staged_events, snapshot, key=key, scope=scope, key_version=key_version)
        if ingestion["event_rows"] != quality["source_events"]:
            raise ValueError("Ingestion and curation event counts differ.")
        if ingestion["unique_case_ids"] != sum(quality["case_statuses"].values()):
            raise ValueError("Ingestion and curation case counts differ.")

        (work / "ingestion_report.json").rename(snapshot / "ingestion_report.json")
        if verify_sql:
            print("Running the optional SQL checks before publication.", flush=True)
            verify_for_review(snapshot, staged_events)
        snapshot.rename(output)
    return quality


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--output", type=Path, required=True, help="New snapshot directory")
    parser.add_argument("--scope", required=True, help="Resource scope shared by linked datasets")
    parser.add_argument("--key-version", required=True, help="Version label for the resource key")
    parser.add_argument("--expected-counts", nargs=2, type=int, metavar=("TRACES", "EVENTS"),
                        help="Counts from an independent source when DATA.xml is unavailable")
    parser.add_argument("--counts-source", help="Publication reference for --expected-counts")
    parser.add_argument("--verify-sql", action="store_true",
                        help="Run optional local SQL checks before publishing")
    args = parser.parse_args()
    if (args.expected_counts is None) != (args.counts_source is None):
        parser.error("--expected-counts and --counts-source must be supplied together.")

    try:
        key = bytes.fromhex(os.environ.get("WORKFLOWIQ_RESOURCE_KEY_HEX", ""))
        if len(key) < 32:
            raise ValueError
    except ValueError:
        parser.error("Set WORKFLOWIQ_RESOURCE_KEY_HEX to at least 32 bytes encoded as hex.")

    try:
        expected = None
        if args.expected_counts is not None:
            traces, events = args.expected_counts
            expected = ExpectedCounts(traces, events, args.counts_source)
        quality = run_batch(args.raw_dir, args.output, key=key, scope=args.scope,
                            key_version=args.key_version, expected=expected,
                            verify_sql=args.verify_sql)
    except (OSError, ValueError, ParseError) as exc:
        parser.exit(1, f"Batch failed: {exc}\n")
    print(f"Published {args.output} with {quality['clean_events']:,} clean events, "
          f"{quality['rejected_events']:,} rejected events and "
          f"{sum(quality['case_statuses'].values()):,} cases.")


if __name__ == "__main__":
    main()
