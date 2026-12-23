"""Run the BDA 2 demo with a synthetic loan log and temporary local artifacts."""

import json
import secrets
from datetime import UTC, datetime
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

import pyarrow.compute as pc
import pyarrow.parquet as pq

from bigdata.batch.run_bpi2017 import run_batch
from bigdata.ingestion.ingest_bpi2017 import ExpectedCounts
from bigdata.quality.validate_snapshot import validate_snapshot
from bigdata.streaming.reconcile_replay import REPLAY_COLUMNS, reconcile_replay
from bigdata.warehouse.query_snapshot import query_analytics


def main():
    fixture = Path(__file__).resolve().parents[1] / "tests/fixtures/bda2_demo.xml"
    with TemporaryDirectory(prefix="workflowiq-bda2-demo-") as temporary:
        work = Path(temporary)
        copyfile(fixture, work / "BPI Challenge 2017.xes")
        snapshot = work / "snapshot"
        run_batch(work, snapshot, key=secrets.token_bytes(32), scope="synthetic-demo",
                  key_version="ephemeral", expected=ExpectedCounts(3, 9, "Synthetic demo fixture"),
                  verify_sql=True)

        start, end = datetime(2016, 1, 1, 9, tzinfo=UTC), datetime(2016, 1, 1, 10, tzinfo=UTC)
        clean = pq.read_table(snapshot / "clean_events.parquet", columns=list(REPLAY_COLUMNS),
                              partitioning=None)
        reference = clean.filter(pc.and_(pc.greater_equal(clean["timestamp"], start),
                                        pc.less(clean["timestamp"], end)))
        received = work / "committed-parts"
        received.mkdir()
        pq.write_table(reference, received / "part-0001.parquet")
        pq.write_table(reference.slice(0, 1), received / "part-0002-retry.parquet")
        replay = reconcile_replay(snapshot, received, start, end)
        if not replay["passed"]:
            raise SystemExit("Synthetic replay parity check failed.")
        print(json.dumps({
            "published_validation": json.loads(
                (snapshot / "validation_report.json").read_text(encoding="utf-8")
            ),
            "reopened_tables": validate_snapshot(snapshot)["table_rows"],
            "case_outcomes": query_analytics(snapshot, "case_outcomes"),
            "synthetic_replay_after_retry": replay,
        }, indent=2))


if __name__ == "__main__":
    main()
