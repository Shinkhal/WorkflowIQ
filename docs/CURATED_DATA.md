# BPI 2017 curated data contract — v1

This is the offline foundation, not the Spark/Hive or Kafka implementation.
Keep all event-level datasets in the restricted workspace; only aggregate reports may be shared.

## Run the local batch

Install `requirements/ingestion.txt`, stage the XES log and the team's `DATA.xml` in `data/raw/`,
and load `WORKFLOWIQ_RESOURCE_KEY_HEX` from the team's secret store. The key must
contain at least 32 bytes encoded as hexadecimal. Run the batch from the repository root.

```bash
python -m bigdata.batch.run_bpi2017 --output data/processed/curated-v1-batch-001 --scope bpi2017-team --key-version v1
```

Use `--raw-dir` if the inputs are staged elsewhere. The command creates a new
snapshot with four curated Parquet tables, an ingestion report and a quality
report. PyArrow reopens the tables to check the schemas and row counts, and the
batch reconciles event and case totals across stages before publishing. The
temporary staging Parquet is removed at the end of the
run. An existing snapshot is preserved. Use a new output directory for each
successful run and retry a failed run with the same output path after fixing
its inputs. Use the same scope and key version for linked datasets and replay.

For the local review run, install `requirements/bda2.txt` and add `--verify-sql`.
The batch then runs an independent SQL read before publication to verify case
rollups, ordering, stable IDs, offer resolution, the prediction cutoff and
preservation of the source event identity multiset across clean and rejected
outputs. It writes an additional `validation_report.json`. DuckDB is an
opt-in local tool. The core batch requires only the existing ingestion dependencies.

If the team's `DATA.xml` is unavailable, pass the trace and event counts plus a
reference to independently published metadata. For the full application archive,
the challenge organizers publish the values used below. The ingestion audit
records the actual reference. [BPI 2017 challenge data description](https://ais.win.tue.nl/bpi/2017/challenge.html#the_data)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/bda2.txt
.\.venv\Scripts\python.exe -m bigdata.batch.run_bpi2017 --output data/processed/curated-v1-batch-001 --scope bpi2017-team --key-version v1 --expected-counts 31509 1202267 --counts-source 'https://ais.win.tue.nl/bpi/2017/challenge.html#the_data' --verify-sql
.\.venv\Scripts\python.exe -m bigdata.quality.validate_snapshot --snapshot data/processed/curated-v1-batch-001
```

The validation command can reopen old standalone snapshots with a quality report.
Use `--staged-events` to add identity-level source reconciliation when that original
staging file is still available. The batch runs this check before publication
when `--verify-sql` is set.

## Run the stages separately

From the repository root with the ingestion dependencies installed:

```bash
python bigdata/ingestion/ingest_bpi2017.py
# Set WORKFLOWIQ_RESOURCE_KEY_HEX from an access-controlled secret store:
# at least 32 random bytes encoded as hexadecimal; never commit the key.
python -m bigdata.quality.curate_events --output data/processed/curated-v1 \
  --scope bpi2017-team --key-version v1
```

Use the same scope and key version for linked datasets and future Kafka replay. Choose a new
output directory for each run. Existing snapshots are not overwritten. A snapshot is published
only after the Parquet row counts are verified. The JSON report includes scope and key version,
not the key. The rejected file retains original values for local debugging and MUST NOT be
distributed to dashboards or external consumers.

| File | Contract |
|---|---|
| events.parquet (ingestion) | Lossless mapped staging data; nullable schema; original event identifiers |
| ingestion_report.json | Source counts, expected counts, quality flags and UTC range |
| clean_events.parquet | Required fields non-null; retains valid repeated events; source resource removed; HMAC resource_id; retrospective attributes |
| rejected_events.parquet | Original invalid rows with rejection reason list; restricted |
| case_summary.parquet | One row per identified case, including rejected-only cases; status, start, terminal, last observed, counts, TAT; retrospective only |
| prediction_events.parquet | Restricted point-in-time input columns; completed cases truncated at terminal, observed open prefixes retained; ambiguous cases excluded |
| quality_report.json | Reconciled counts, terminal status distribution, activity/lifecycle and offer mapping audit |
| validation_report.json | Optional SQL schema and row-check results, table counts, case statuses and stages checked |

`case_summary.case_id` is unique within a snapshot. Join `clean_events.case_id`
to it for retrospective analysis. A case with only rejected rows can appear in
the summary without matching clean events. Predictive consumers should read
`prediction_events` and join the case summary only when building supervised
labels. Use `event_index` to order a case's events and the staging or clean
table's `event_id` to identify events for replay deduplication. Join retrospective
offer events within `(case_id, resolved_offer_id)` when the offer is resolved.

### Curated event dictionary

The [staging dictionary](DATA_CONTRACT.md#parquet-schema) defines the inherited
field types. The [schema code](../bigdata/quality/curate_events.py) is the executable
definition.

| Table | Column rules |
|---|---|
| `clean_events` | Inherits the staging columns except `resource`. `event_id`, `case_id`, `activity`, `timestamp`, `source_order`, `event_index` and `suspected_duplicate` are required. Other inherited fields remain nullable. `resource_id` holds a scoped pseudonym when present. Adds nullable string `resolved_offer_id`. |
| `rejected_events` | Inherits all nullable staging fields with their original values. Adds required `rejection_reasons`, a nonempty list of strings. A missing or blank case key leaves the row unattributed. |
| `prediction_events` | `case_id` and `activity` are required strings, `event_index` is required `int32` and `timestamp` is required UTC microseconds. `lifecycle`, `event_origin`, `action` and `resource_id` are nullable strings. `(case_id, event_index)` identifies an observed row. |

Input must be the v1 ingestion export, contiguous by case. Required identity, timestamp,
activity, source order, index and duplicate flag are validated. Conflicting repeated source
or generated event IDs quarantine every occurrence, rather than arbitrarily selecting one.
Identical payloads with distinct IDs are flagged but retained. Missing source_event_id alone
does not invalidate an otherwise identified event. Invalid aliases are quarantined. Cases
with rejected rows are ambiguous and excluded from supervised data. Rows missing case ID
are counted but cannot be attributed to a case. The source count equals accepted plus rejected.
The HMAC uses the full digest of scope + NUL + source label; missing labels stay null.

## Case semantics and prediction boundary

- Start: exactly one A_Create Application, at event index zero; otherwise ambiguous.
- Decision endpoint: exactly one A_Pending, A_Denied or A_Cancelled and no later
  application-state event. Status values are pending, denied and cancelled. Pending is the
  dataset's successful decision endpoint for this analytical definition, not proof of disbursement.
- Repeated or conflicting terminal events, invalid starts and cases affected by rejected rows
  are ambiguous. No recognized terminal after a valid start is open/right-censored.
- TAT hours = decision timestamp minus creation timestamp, null for open/ambiguous cases.
  O_Accepted, O_Refused, A_Accepted, A_Complete and W_* lifecycle completions
  are not application terminal events. Keep all post-decision work/offer events for retrospective
  discovery, but stop predictive decision-time traces at the terminal event.
- Last observed event is not a reliable decision endpoint. Do not call transition gaps service
  or waiting times; W_* repeated names may represent lifecycle transitions, not rework.
- The predictive event table uses a conservative allowlist of observed event attributes:
  case_id, event_index, activity, timestamp, lifecycle, event_origin, action, resource_id.
  IDs/order fields are not raw model features. Do not expose trace-level attributes, offer terms,
  credit_score, accepted, selected, resolved_offer_id, full-case counts or future flags to the
  model. Labels can use case summary only in the target-building stage.
- Offer resolution is retrospective: for O_Create Offer, require the creation's source_event_id
  to match exactly one later O_Created row's offer_id in that case and exactly one creation
  event with that source_event_id. No timing-based guessing. Unmatched rows stay null.
  Explicit offer IDs on non-creation rows are preserved.

The endpoint definition is a documented project convention; confirm it with the mentor.
The local snapshot supports discovery, baseline development and simulation-input investigation.
It does not yet provide distributed execution, model training or reliable service-time estimates.

## Case summary columns

All timestamps are UTC with microsecond precision. The v1 writer declares all
columns nullable in Parquet. The validated dataset always has a case key, status,
completion flag and counts. Counts are zero when the matching events or entities
are absent.

| Column | Type | Meaning |
|---|---|---|
| `case_id` | string | Unique application key in this snapshot. |
| `start_timestamp` | timestamp | Creation time when there is one accepted creation event at index zero. |
| `terminal_timestamp` | timestamp | Decision endpoint time for a completed case. |
| `last_observed_timestamp` | timestamp | Time of the last accepted event. Null for a rejected-only case. |
| `terminal_activity` | string | Activity at the verified decision endpoint. |
| `terminal_event_index` | int32 | Position of the verified endpoint in the event sequence. |
| `case_status` | string | `pending`, `denied`, `cancelled`, `open` or `ambiguous`. |
| `event_count` | int64 | Accepted events, including any after the decision endpoint. |
| `rejected_event_count` | int64 | Rejected events attributable to this case. |
| `post_terminal_event_count` | int64 | Accepted events after the terminal activity when exactly one was observed. |
| `offer_count` | int64 | Distinct resolved offer IDs among accepted events. |
| `resource_count` | int64 | Distinct non-null resource pseudonyms among accepted events. |
| `tat_hours` | float64 | Hours from creation to the verified decision endpoint. |
| `is_completed` | boolean | Whether the case satisfies the start and endpoint rules. |

The endpoint fields and `tat_hours` are null for open and ambiguous cases.

## Synthetic example

`DEMO-1` creates an application at 09:00 UTC, gets a verified `A_Pending` decision
at 10:00, and has a work event at 10:30. The clean table retains all five events
and the case summary records `tat_hours = 1.0`, `event_count = 5` and
`post_terminal_event_count = 1`. The prediction table ends at the decision.
`DEMO-2` retains two `A_Submitted` events at the same timestamp using source order.
`DEMO-3` has one reject with `missing_timestamp`, a summary marked `ambiguous`,
and zero prediction rows. [Synthetic XES fixture](../tests/fixtures/bda2_demo.xml)

## Full dataset verification (17 December 2026)

Executed locally against the original BPI 2017 archive with the pinned ingestion dependencies.

| Metric | Observed |
|---|---:|
| Source traces / unique cases | 31,509 |
| Source events / accepted events | 1,202,267 |
| Rejected events | 0 |
| Distinct activities / lifecycle transitions | 26 / 7 |
| Matched offer creation events | 42,995 of 42,995 |
| Pending endpoint | 17,228 |
| Denied endpoint | 3,751 |
| Cancelled endpoint | 10,431 |
| Open | 98 |
| Ambiguous (repeated terminal) | 1 |
| Cases with recognized unique endpoint and post-terminal events | 31,410 |
| Events in conservative prediction table | 1,147,240 |

The one ambiguous case contains two A_Denied events. The 31,410 completed cases
all have observed post-decision events under our endpoint convention; therefore the
last raw event would be an incorrect surrogate for the defined decision endpoint.
The full corpus matched the metadata counts, and the snapshot reconciled all event rows.
No primary IDs or resource key are included in this report.
