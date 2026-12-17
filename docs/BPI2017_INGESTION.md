# BPI Challenge 2017 ingestion

Use Python 3.11. In the repository root, install the ingestion dependencies once with `python -m pip install -r requirements/ingestion.txt`. Put `DATA.xml` and `BPI Challenge 2017.xes.gz` in `data/raw/`. An extracted `BPI Challenge 2017.xes` also works.

Run this command from the repository root to regenerate and verify `data/processed/events.parquet`.

```bash
python bigdata/ingestion/ingest_bpi2017.py
```

The BPI-specific flat XES reader streams traces (including gzip and namespaced XES), and the script writes Parquet rows in batches. It retains global ID sets for duplicate detection, so memory usage still grows with the number of unique IDs. PM4Py remains the process-mining dependency. The script prints the expected and observed counts, count differences, quality flags, and UTC time range and saves them in `data/processed/ingestion_report.json` after successful verification. It reopens the Parquet file to verify the schema, row count, and unique case count before replacing the output. Raw inputs and generated Parquet stay local.

## Event columns

Each row represents one recorded event. The application fields are copied to every event in that application. Offer fields come from the individual event and are null when absent. An application can have several offers. The raw offer ID is preserved; use the verified retrospective `resolved_offer_id` produced by the [curation pipeline](CURATED_DATA.md) for joins.

| Column | Type | Meaning and source |
|---|---|---|
| `event_id` | string | Stable ID built from the dataset name, `case_id`, and `source_order` |
| `case_id` | string | Application ID from the trace's `concept:name` |
| `activity` | string | Event's `concept:name` |
| `timestamp` | UTC timestamp (microseconds) | Event's `time:timestamp` |
| `source_order` | integer | Original zero-based event position within the trace |
| `event_index` | integer | Zero-based event position after sorting each application by UTC time, then by `source_order` |
| `resource`, `resource_id` | nullable string | Two names for the source resource identifier, `org:resource` |
| `lifecycle_transition`, `lifecycle` | nullable string | Two names for `lifecycle:transition`, such as start or complete |
| `source_event_id` | nullable string | Source `EventID` supplied by the log |
| `event_origin` | nullable string | Source `EventOrigin` |
| `action` | nullable string | Source `Action` recorded on the event |
| `application_type` | nullable string | Trace's `ApplicationType` |
| `loan_goal` | nullable string | Trace's `LoanGoal` |
| `requested_amount` | nullable float | Trace's `RequestedAmount` |
| `offer_id` | nullable string | Event's `OfferID` |
| `offered_amount` | nullable float | Event's `OfferedAmount` |
| `first_withdrawal_amount` | nullable float | Event's `FirstWithdrawalAmount` |
| `monthly_cost` | nullable float | Event's `MonthlyCost` |
| `number_of_terms` | nullable integer | Event's `NumberOfTerms` |
| `credit_score` | nullable integer | Historical `CreditScore` from the event |
| `selected`, `accepted` | nullable boolean | Event's `Selected` and `Accepted` fields |
| `suspected_duplicate` | boolean | A repeated source event ID or an identical mapped event in the same application |

The file includes `resource_id` and `lifecycle` for the [canonical event contract](DATA_CONTRACT.md). IDs remain strings. A timestamp without an offset is treated as UTC. Missing or unreadable timestamps are counted together. The corresponding rows keep a null timestamp and sort after timed events in source order. Missing activities are reported and kept as null. Confirm when application and offer attributes become available before using them for prediction.

To review possible duplicates, filter on `suspected_duplicate`. The flag marks occurrences after the first in source order. A payload match compares the mapped case, activity, timestamp, and other source fields while ignoring event IDs, positions, and the flag itself. Repeated activities and flagged rows are retained.

A scan of the original BPI 2017 XES found 1,202,267 distinct `EventID` values across 1,202,267 events, with every ID present. The ingestion checks source event IDs across the whole log. If an ID appears again in another application, the later occurrence is flagged.

## Validation report

The local dataset matched the `DATA.xml` counts. The reopened Parquet matched the event schema and both validated counts.

| Check | Expected | Observed |
|---|---:|---:|
| XES application traces | 31,509 | 31,509 |
| Unique application IDs in Parquet | 31,509 | 31,509 |
| XES events | 1,202,267 | 1,202,267 |
| Parquet rows | 1,202,267 | 1,202,267 |

- UTC coverage runs from `2016-01-01T09:51:15.304Z` to `2017-02-01T14:11:03.499Z`.
- Missing case IDs, missing activities, and missing or invalid timestamps each occurred on 0 rows.
- Repeated source event IDs, repeated payloads, and suspected duplicate rows each totaled 0. Empty traces and traces with missing or repeated case IDs also totaled 0.
- Offer IDs are present on 150,854 rows.

On a count mismatch, the script reports the difference at each stage and stops before replacing the output. Compare the XES trace and event counts with `DATA.xml` to identify a source mismatch. Check empty traces, missing trace IDs, and repeated trace IDs when the unique application count differs. Compare the output row count with the source event count to check the row mapping.

