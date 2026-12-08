# Canonical event schema (proposal)
| Field | Type | Meaning |
|---|---|---|
| event_id | string | Stable unique event identifier |
| case_id | string | Loan application case |
| activity | string | Recorded loan workflow activity |
| timestamp | UTC timestamp | Event occurrence time |
| lifecycle | nullable string | Start/complete or other transition |
| resource_id | nullable string | Pseudonymized resource |
| source_order | integer | Deterministic tie breaker |

Map actual XES attributes after inspection. Preserve source ordering for equal timestamps; do not infer causal order from ties. Partition curated data by event date where useful. Version schemas and record rejected rows. Streaming replay must distinguish event time from ingestion time and deduplicate by event ID.

Candidate case-level attributes: requested amount, application type and loan goal. Confirm source names, availability at prediction time and missingness before adding them to the versioned schema. Do not use final loan outcomes as prefix features.
