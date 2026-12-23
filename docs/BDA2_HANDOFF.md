# BDA 2 warehouse and integration handoff

## Run from a fresh checkout

Use Python 3.11. On Windows, run the virtual environment executable directly.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt
.\.venv\Scripts\python.exe -m pip install -r requirements/bda2.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m scripts.demo_bda2
```

Use `python3.11 -m venv .venv` and `.venv/bin/python` on Linux. If `py -3.11`
cannot find the launcher registration but `python --version` reports 3.11, use
`python -m venv .venv`. `requirements/bda2.txt` adds the optional local SQL
checks and queries. The baseline requirements and default batch do not need
it. The demo generates an isolated synthetic snapshot and
prints aggregate JSON. It should show eight accepted events, one rejected
event, three cases, seven prediction events and a six-event replay window.
Replaying one identical row gives seven received rows and six unique IDs.
The temporary artifacts are removed when the demonstration exits.

For the real log, use the [batch runbook](CURATED_DATA.md#run-the-local-batch).
Stage the application XES and the team's metadata in the restricted workspace.
When the team metadata is unavailable, use the organizer reference documented
in that runbook. Load the resource key through the team's existing secret store.

```mermaid
flowchart LR
  XES[Application XES] --> Stage[Validated event Parquet]
  Metadata[Independent source counts] --> Stage
  Stage --> Curate[Curated Parquet and quality audit]
  Stage --> Verify[Parquet checks and optional local SQL review]
  Curate --> Verify
  Verify --> Snapshot[Published snapshot]
  Snapshot --> Analytics[SQL operations aggregates]
  Snapshot --> Discovery[Process discovery and simulation]
  Snapshot --> Predict[Prediction-safe observed events]
  Snapshot --> Reconcile[Bounded replay reconciliation]
  Sink[BDA 1 committed replay sink] --> Reconcile
```

## Warehouse tables and consumers

The snapshot path identifies a data version. Each file has a fixed grain and
its rows belong to one snapshot. Select a single snapshot explicitly in every
run so tools cannot join rows from different source dates or key versions.

| Consumer | Table or view | Grain and usage |
|---|---|---|
| AIML 1 process mining | `clean_events` | One event per `event_id`. Group by `case_id` and sort by `event_index`; retain lifecycle and post-decision work for retrospective discovery. |
| AIML 2 prediction | `prediction_events` | One observed row per `(case_id, event_index)`. Join `case_summary` in label construction only. Open cases supply observed next-activity pairs. |
| AIML 3 simulation | `clean_events`, `case_summary` | Join on `case_id` for throughput and completed TAT calibration. Interpret gaps as elapsed time pending reliable lifecycle and staffing assumptions. |
| API and dashboard | `case_outcomes`, `daily_application_flow`, `activity_volume` | Aggregate by outcome, UTC day, or activity and lifecycle. Use `case_summary` once per case for TAT denominators. |
| BDA 1 replay | Bounded projection of `clean_events` | Same stable event keys, UTC event time and scoped resource pseudonyms. An operational sink may add broker offsets and ingestion time. |
| Restricted quality review | `rejected_events`, JSON audits | Rejected source rows stay restricted. The aggregate reports contain counts and named checks. |

The local operations views are embedded SQL over Parquet. They require no server or
duplicate materialized database. `daily_application_flow` groups recorded valid
creation timestamps and verified decisions separately. A calendar day absent
from both groups is absent from the result. Dashboard consumers can join their
own calendar dimension to fill missing dates. `case_outcomes` only uses
completed cases in the TAT mean and returns null without a completed case.

```powershell
.\.venv\Scripts\python.exe -m bigdata.warehouse.query_snapshot --snapshot data/processed/curated-v1-batch-001 --view case_outcomes
```

These SQL examples run after `register_analytics` opens the snapshot in a
DuckDB session. The operations API can consume the aggregates once endpoints
are agreed.

```sql
SELECT case_status, cases, completed_cases, mean_completed_tat_hours
FROM case_outcomes ORDER BY case_status;

SELECT day_utc, observed_creations, verified_decisions
FROM daily_application_flow ORDER BY day_utc;

SELECT c.case_status, count(*) AS observed_events
FROM clean_events e JOIN case_summary c USING (case_id)
GROUP BY c.case_status;
```

The Parquet contract maps to external warehouse tables when shared storage is
available. Use a release-specific storage path and UTC timestamps. If later
logs span multiple years, benchmark pruning for queries filtered by UTC event
month and size files to avoid small-file overhead before partitioning event
tables. Keep each case summary scoped to its snapshot. Time partitions can
contain fragments of multiple cases, so replay and process mining must use
explicit case/event ordering. Publish a catalog version only after validation.

## Batch orchestration and recovery

Schedule the same batch command with a run-specific output directory under
`data/processed/`. Pass the raw-data path, resource scope, key version and
independent count reference as inputs. Ingestion verifies source and staging
counts, curation writes and reopens the four tables, and the batch reconciles
totals before renaming the staged directory into its final location. In a local
review run, `--verify-sql` also checks table contents and relationships before
that rename.
Use the batch process exit status as the scheduler success criterion. Capture
stdout and stderr in the restricted workspace and use the published reports
to record aggregate outcomes. Consumers should receive the successful snapshot
path from orchestration rather than picking a directory by modification time.

For a failed run with no published target, correct the reported input or
validation issue and reuse its target. If the target exists, validate and
reuse it or launch a new snapshot with its own output path. A running or
force-stopped process can leave a hidden staging directory. Keep it out of
consumer configuration and review it locally before cleaning it up.

| Symptom | Recovery |
|---|---|
| Activation blocked or pytest missing | Run `.\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt`, then call pytest directly via that executable. |
| XES or `DATA.xml` missing | Check `--raw-dir` and the expected gzip or extracted filename. Use genuine metadata or the cited organizer reference. |
| Key missing or malformed | Load the scoped hex key from the approved store in the job's environment and rerun. |
| Source or schema count mismatch | Check the dataset release, expected metadata and stage audit before changing any input. |
| Integrity check fails at publication | Inspect the named failed check and regenerate from the same staged source after correction. Do not advance the consumer snapshot pointer. |
| Replay returns nonzero | Compare the exact window, sink projection, key scope and checkpoint recovery logs with BDA 1. Inspect counts without copying event rows to shared logs. |

## Replay contract and restart test

Proposed interface for BDA 1 review. Export a **committed** Parquet file or
directory for exactly one half-open event-time window `[start, end)`. Emit
`event_id`, `case_id`, `event_index`, `source_order`, `activity`, `timestamp`,
`lifecycle`, `event_origin`, `action`, and `resource_id` using the clean-event
types. In Spark, use UTC session time, preserve microsecond precision and read
back the physical timestamp and integer types. Persist the resource scope and
key version with the replay run. Keep source resource labels in the restricted
ingestion area. Optional sink columns such as checkpoint offsets are outside
the payload equality check.

```powershell
.\.venv\Scripts\python.exe -m bigdata.streaming.reconcile_replay --snapshot data/processed/curated-v1-batch-001 --received data/interim/replay-committed --start 2016-01-01T00:00:00Z --end 2016-01-02T00:00:00Z
```

The comparator scans the expected time window and committed sink rows. It checks
missing or extra IDs, invalid reference keys, payload changes, and out-of-window
events. An identical repeat adds to the retry count while preserving unique ID
parity. A repeated key with a different payload fails. A sink promising unique
physical rows should also require `identical_duplicate_rows == 0` in its
integration test.

For the real restart test, BDA 1 records a Kafka offset range, runs a bounded
replay, interrupts it after a committed sink batch, resumes with the same
checkpoint and exports the committed data. Run reconciliation on the resumed
output and compare the aggregate totals with an uninterrupted run. An agreed
sink, broker and Spark runtime are required for that test. The local demo
exercises replay parity after a simulated duplicate delivery through Parquet.

## Technology and ownership decisions

| Technology | Role and implementation status |
|---|---|
| Python, PyArrow, Apache Parquet | Implemented for streamed XES mapping, explicit schemas, compressed columnar storage and immutable snapshots. |
| DuckDB and SQL | Optional local review tooling for independent readback, analytics and replay diagnostics. Pin lives in `requirements/bda2.txt`. Permanent warehouse adoption would require a team decision. [DuckDB Parquet documentation](https://duckdb.org/docs/stable/data/parquet/overview) |
| Spark, PySpark and Spark SQL | Candidate for distributed scans and replay. Reuse the Parquet contracts and parity checks before adding a second implementation. The repository's Spark 3.5 requirement needs a supported JVM such as Java 17. [Spark 3.5 runtime requirements](https://spark.apache.org/docs/3.5.8/) |
| Kafka and Spark Structured Streaming | BDA 1 owns transport and live checkpoints. BDA 2 supplies the comparison contract and CLI. |
| Hadoop, HDFS and Hive | Planned shared storage and external table catalog when the team has provisioned services. These add cluster access, permissions and publishing work. |
| Apache Airflow | Planned when the team has a scheduler. The existing batch command is its task boundary and owns validation and snapshot publication. |
| PostgreSQL and Docker Compose | Compose currently defines optional PostgreSQL and Redis. PostgreSQL fits API metadata and serving aggregates when needed. Bulk event storage stays in Parquet for this milestone. |

Decision dependencies are the decision endpoint convention and metric denominators
with AIML 1 and the mentor, allowed model inputs with AIML 2, and the replay
sink, schema and restart window with BDA 1. The dashboard team should agree
its period aggregation and suppression rules before serving metrics outside
the restricted workspace.

## Verification evidence

The full 4TU application archive yielded 31,509 cases, 1,202,267 accepted
events, zero rejects and 1,147,240 prediction rows. The independent readback
found zero staging identity, case, offer or prediction mismatches. The run
used expected totals published by the challenge organizers because the team's
`DATA.xml` was unavailable in the checkout. [Application archive](https://data.4tu.nl/file/34c3f44b-3101-4ea9-8281-e38905c68b8d/f3aec4f7-d52c-4217-82f4-57d719a8298c) · [Published count reference](https://ais.win.tue.nl/bpi/2017/challenge.html#the_data)

A PyArrow export for 2016-01-01 UTC produced 126 replay reference events. The
local replay comparator matched all 126. Adding five identical retries yielded
131 received rows with the same 126 unique IDs and zero conflicts. The result
covers the Parquet interface. Live checkpoint restart evidence is still needed
from BDA 1.
