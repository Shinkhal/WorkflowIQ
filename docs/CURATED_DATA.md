# BPI 2017 curated data contract — v1

This is the offline foundation, not the Spark/Hive or Kafka implementation.
Keep all event-level datasets in the restricted workspace; only aggregate reports may be shared.

## Reproduce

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
