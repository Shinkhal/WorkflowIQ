# Canonical event schema (proposal)
| Field | Type | Meaning |
|---|---|---|
| event_id | string | Stable unique event identifier |
| case_id | string | Loan application case |
| activity | string | Recorded loan workflow activity |
| timestamp | UTC timestamp | Event occurrence time |
| lifecycle | nullable string | Start/complete or other transition |
| resource_id | nullable string | Pseudonymized resource |
| source_order | integer | Zero-based event position in its original trace |
| event_index | integer | Zero-based position in the case after sorting by UTC timestamp and source order |
| offer_id | nullable string | Source offer identifier when available |

Use one row per event. Confirm the exact XES attribute names during the audit. Derive the BPI event ID from the dataset identifier, case ID and original source order using an unambiguous encoding. Preserve source IDs as strings. Preserve source ordering for equal timestamps; do not infer causal order from ties. Partition curated data by event date where useful. Version schemas and record rejected rows. Streaming replay must distinguish event time from ingestion time and deduplicate by event ID.

Candidate case-level attributes: requested amount, application type and loan goal. Confirm source names, availability at prediction time and missingness before adding them to the versioned schema. Do not use final loan outcomes as prefix features.
