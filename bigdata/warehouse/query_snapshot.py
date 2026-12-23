"""Query local curated Parquet through read-only analytical views."""

import argparse
import json
from pathlib import Path

import duckdb

ANALYTICS_SQL = Path(__file__).with_name("analytics.sql")
VIEWS = {
    "case_outcomes": "case_status",
    "daily_application_flow": "day_utc",
    "activity_volume": "activity, lifecycle",
}


def register_analytics(connection, snapshot: Path):
    connection.execute("SET TimeZone = 'UTC'")
    for table in ("case_summary", "clean_events"):
        connection.read_parquet(
            str(snapshot / f"{table}.parquet"), hive_partitioning=False,
        ).create_view(table)
    connection.execute(ANALYTICS_SQL.read_text(encoding="utf-8"))


def query_analytics(snapshot: Path, view: str) -> list[dict]:
    sort_columns = VIEWS[view]
    with duckdb.connect(config={"threads": 2}) as connection:
        register_analytics(connection, snapshot)
        result = connection.execute(f"SELECT * FROM {view} ORDER BY {sort_columns}")
        columns = [column[0] for column in result.description]
        return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--view", choices=VIEWS, default="case_outcomes")
    args = parser.parse_args()
    try:
        rows = query_analytics(args.snapshot, args.view)
    except (OSError, duckdb.Error):
        parser.exit(1, "Warehouse query failed. Check the curated snapshot path and schemas.\n")
    print(json.dumps(rows, default=str, indent=2))


if __name__ == "__main__":
    main()
