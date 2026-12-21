"""Reconcile curated Parquet independently using Arrow schemas and SQL row checks."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb
import pyarrow.parquet as pq

from bigdata.ingestion.ingest_bpi2017 import EVENT_SCHEMA
from bigdata.quality.curate_events import (
    CASE_SCHEMA,
    CLEAN_SCHEMA,
    PREFIX_SCHEMA,
    REJECT_SCHEMA,
    TERMINALS,
)

SNAPSHOT_SCHEMAS = {
    "clean_events": CLEAN_SCHEMA,
    "rejected_events": REJECT_SCHEMA,
    "case_summary": CASE_SCHEMA,
    "prediction_events": PREFIX_SCHEMA,
}
SNAPSHOT_CHECKS = Path(__file__).with_name("snapshot_checks.sql")
IDENTITY_COLUMNS = (
    'case_id, event_id, source_event_id, source_order, event_index, activity, "timestamp"'
)


def query_counts(connection, sql, parameters=None):
    cursor = connection.execute(sql, parameters)
    return dict(zip((column[0] for column in cursor.description), cursor.fetchone(), strict=True))


def verify_staging(connection, staging: Path, expected_rows: int) -> int:
    """Check the staging identity multiset is conserved across accepted and rejected rows."""
    if not pq.read_schema(staging).equals(EVENT_SCHEMA):
        raise ValueError("Unexpected schema for staging events.")
    connection.read_parquet(str(staging), hive_partitioning=False).create_view("staging_events")
    rows = connection.execute("SELECT count(*) FROM staging_events").fetchone()[0]
    if rows != expected_rows:
        raise ValueError("Staging row count differs from accepted plus rejected rows.")
    # Balance each identity's multiplicity, including duplicates and nullable rejected keys.
    return connection.execute(f"""
        WITH identities AS (
            SELECT {IDENTITY_COLUMNS}, 1 AS delta FROM staging_events UNION ALL
            SELECT {IDENTITY_COLUMNS}, -1 AS delta FROM clean_events UNION ALL
            SELECT {IDENTITY_COLUMNS}, -1 AS delta FROM rejected_events
        ), balances AS (
            SELECT sum(delta) AS balance FROM identities GROUP BY {IDENTITY_COLUMNS}
            HAVING sum(delta) > 0
        )
        SELECT coalesce(sum(balance), 0) FROM balances
    """).fetchone()[0]


def validate_snapshot(snapshot: Path, *, staging: Path | None = None) -> dict:
    with TemporaryDirectory(prefix="workflowiq-sql-check-") as scratch, duckdb.connect(config={
        "threads": 2, "memory_limit": "384MB", "temp_directory": scratch,
        "preserve_insertion_order": False,
    }) as connection:
        counts = {}
        for table, schema in SNAPSHOT_SCHEMAS.items():
            path = snapshot / f"{table}.parquet"
            with pq.ParquetFile(path) as parquet:
                if not parquet.schema_arrow.equals(schema):
                    raise ValueError(f"Unexpected Parquet schema for {table}.")
                counts[table] = parquet.metadata.num_rows
            connection.read_parquet(str(path), hive_partitioning=False).create_view(table)

        connection.execute("CREATE TEMP TABLE terminal_states (activity VARCHAR, status VARCHAR)")
        connection.executemany("INSERT INTO terminal_states VALUES (?, ?)", list(TERMINALS.items()))
        checks = query_counts(connection, SNAPSHOT_CHECKS.read_text(encoding="utf-8"))
        source_rows = counts["clean_events"] + counts["rejected_events"]
        if staging is not None:
            checks["staging_identity_differences"] = verify_staging(connection, staging, source_rows)

        failures = {name: count for name, count in checks.items() if count}
        if failures:
            raise ValueError(f"Snapshot integrity check failed: {failures}")

        statuses = dict(connection.execute(
            "SELECT case_status, count(*) FROM case_summary GROUP BY case_status"
        ).fetchall())

    quality = json.loads((snapshot / "quality_report.json").read_text(encoding="utf-8"))
    if (quality.get("schema_version") != "curated-v1"
            or any(quality.get(name, 0) != counts[name]
                   for name in ("clean_events", "rejected_events", "prediction_events"))
            or quality.get("source_events", 0) != source_rows
            or quality.get("case_statuses") != statuses):
        raise ValueError("Quality report totals differ from curated Parquet.")

    ingestion_path = snapshot / "ingestion_report.json"
    if ingestion_path.is_file():
        ingestion = json.loads(ingestion_path.read_text(encoding="utf-8"))
        if (any(ingestion.get(name) != source_rows
                for name in ("expected_events", "source_events", "event_rows"))
                or any(ingestion.get(name) != counts["case_summary"]
                       for name in ("expected_cases", "source_traces", "unique_case_ids"))):
            raise ValueError("Ingestion report totals differ from curated Parquet.")

    return {
        "schema_version": "curated-v1",
        "table_rows": counts,
        "case_statuses": statuses,
        "violations": checks,
        "ingestion_report_checked": ingestion_path.is_file(),
        "staging_identity_checked": staging is not None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--staged-events", type=Path)
    args = parser.parse_args()
    try:
        report = validate_snapshot(args.snapshot, staging=args.staged_events)
    except duckdb.Error:
        parser.exit(1, "Snapshot validation failed while reading Parquet or running SQL.\n")
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Snapshot validation failed: {exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
