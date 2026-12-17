# BPI 2017 event data contract v1

This contract describes `data/processed/events.parquet`. Each row represents one recorded event. Group events by `case_id`. Use `(case_id, offer_id)` where the offer ID is present, since an application can have multiple offers. [Ingestion guide and validation report](BPI2017_INGESTION.md)

## Parquet schema

The table lists columns in file order using the Arrow types returned by PyArrow. All 25 columns are nullable in the file schema. Parquet stores `string` as UTF-8 `BYTE_ARRAY`, `timestamp[us, tz=UTC]` as UTC-adjusted `INT64` in microseconds, `int32` and `int64` as signed `INT32` and `INT64`, `double` as 64-bit `DOUBLE`, and `bool` as `BOOLEAN`.

| Column | Arrow type | Nullable | Meaning and source |
|---|---|---|---|
| `event_id` | `string` | Yes | Stable event key built as `bpi2017:{case_id}:{source_order}` when the case ID is present. |
| `case_id` | `string` | Yes | Loan application ID from the trace's `concept:name`. |
| `activity` | `string` | Yes | Recorded activity from the event's `concept:name`. |
| `timestamp` | `timestamp[us, tz=UTC]` | Yes | Event occurrence time from `time:timestamp`, converted to UTC. |
| `source_order` | `int32` | Yes | Zero-based position in the original trace. |
| `event_index` | `int32` | Yes | Zero-based position within the application after sorting by timestamp and source order. |
| `resource` | `string` | Yes | Source employee or system label from `org:resource`. |
| `resource_id` | `string` | Yes | Compatibility alias for `resource` in the local v1 export. |
| `lifecycle_transition` | `string` | Yes | Recorded event transition from `lifecycle:transition`, such as start or complete. |
| `lifecycle` | `string` | Yes | Compatibility alias for `lifecycle_transition`. |
| `source_event_id` | `string` | Yes | Source event identifier from `EventID`. |
| `event_origin` | `string` | Yes | Recorded origin of the event from `EventOrigin`. |
| `action` | `string` | Yes | Recorded `Action` value on the event. |
| `application_type` | `string` | Yes | Trace-level `ApplicationType`, repeated on every event in the case. |
| `loan_goal` | `string` | Yes | Trace-level `LoanGoal`, repeated on every event in the case. |
| `requested_amount` | `double` | Yes | Trace-level `RequestedAmount`, repeated on every event in the case. |
| `offer_id` | `string` | Yes | Source `OfferID` when recorded on the event. |
| `offered_amount` | `double` | Yes | Recorded offer amount from `OfferedAmount`. |
| `first_withdrawal_amount` | `double` | Yes | Recorded `FirstWithdrawalAmount` associated with the offer. |
| `monthly_cost` | `double` | Yes | Recorded monthly cost from `MonthlyCost`. |
| `number_of_terms` | `int64` | Yes | Recorded number of terms from `NumberOfTerms`. |
| `credit_score` | `int64` | Yes | Historical `CreditScore` recorded on the event. |
| `selected` | `bool` | Yes | Recorded offer selection flag from `Selected`. |
| `accepted` | `bool` | Yes | Recorded offer acceptance flag from `Accepted`. |
| `suspected_duplicate` | `bool` | Yes | Quality flag for a repeated source event ID across the log or an identical mapped event in the same application. |

In the validated 1,202,267-row export, nulls occur in `offer_id`, `offered_amount`, `first_withdrawal_amount`, `monthly_cost`, `number_of_terms`, `credit_score`, `selected`, and `accepted`. The writer fills `source_order`, `event_index`, and `suspected_duplicate` on every row. Missing or unreadable timestamps stay null and sort after timed events.

The seven fields from `offered_amount` through `accepted` are populated on `O_Create Offer` rows in this export. Those rows have a null `offer_id`. The curated pipeline verifies a same-case, unique later `O_Created.OfferID` matching the creation event's `EventID`; it exposes the result as `resolved_offer_id` for retrospective analysis only. All unmatched creation rows remain unresolved. See [curated data contract](CURATED_DATA.md).

## Compatibility and ordering

Both alias pairs are stored in Parquet and carry identical values, including nulls. Read one name from each pair in the local export. Keep source IDs as strings.

Within a case, sort by UTC timestamp and use `source_order` to break ties for a repeatable sequence. For streaming replay, track event time and ingestion time separately and deduplicate using `event_id`. The offline curated v1 snapshot enforces required fields at the Arrow schema level, quarantines invalid rows, and preserves the original raw export. See [curated data contract](CURATED_DATA.md). Partition curated data by event date where useful.

## Resource identifiers

The BPI 2017 organizers describe the released log as anonymized and say the source institution can map its public IDs back to its own systems. The supplied application XES has 149 distinct `org:resource` labels across 1,202,267 events, all in the form `User_<number>`. Treat these as source pseudonyms for employees or systems. [BPI Challenge 2017 data description](https://ais.win.tue.nl/bpi/2017/challenge.html)

The local v1 Parquet copies each source label into both `resource` and `resource_id` for validation and grouping within the dataset. Keep the source labels and the local event export within the restricted workspace.

### Pseudonymization policy

1. Pseudonymize identifiable resource inputs before they enter curated tables. In shared event-level data, include a generated `resource_id` only when resource grouping is needed. Preserve missing labels as null.
2. Generate the full hexadecimal HMAC-SHA-256 digest over `UTF-8(scope) + 0x00 + UTF-8(source_label)` using a key from an access-controlled secret store. Use a distinct printable scope name for each dataset and sharing audience. [ENISA pseudonymisation guidance, section 2.2](https://www.enisa.europa.eu/sites/default/files/publications/ENISA%20Report%20-%20Data%20Pseudonymisation%20-%20Advanced%20Techniques%20and%20Use%20Cases.pdf#page=13)
3. Reuse the scope and key for batch files and replay streams that need to join. Record the scope and key version with the data. When the key changes, regenerate related tables together under a new version.
4. Drop the source `resource` column and any other aliases that still carry source labels from shared extracts. Check that repeated labels map consistently, distinct labels stay distinct, and nulls remain null. Keep source labels, lookup tables, and keys out of shared extracts and logs. Event histories can still be linked through their details, so publish aggregate resource metrics and omit individual resource IDs from public reports.

## Prediction cutoff and leakage

For each prediction, define the cutoff at the last event actually observed for the application. Build features from that prefix and values available at that point. When events share a timestamp, include only the events observed by the cutoff. Leave events with unknown observation time out of time-based features until their availability can be established.

| Fields or derived values | Point-in-time rule |
|---|---|
| `selected`, `accepted` | These flags can reveal later offer decisions. Use them for retrospective analysis or labels where appropriate, and preserve null flags as unknown. For predictions after a decision, use the decision event once it has been observed. |
| `offer_id`, `offered_amount`, `first_withdrawal_amount`, `monthly_cost`, `number_of_terms`, `credit_score` | Check when each offer detail or score first became available. Use only offers and values known by the cutoff. Leave unavailable values missing and avoid filling earlier rows with terms or scores from later events. |
| `application_type`, `loan_goal`, `requested_amount` | The export copies these trace-level values onto earlier events. Verify that the recorded value was known and accurate at the cutoff, especially if an application could be revised later. |
| `activity`, `timestamp`, `lifecycle_transition` / `lifecycle`, `event_origin`, `action`, `resource` / `resource_id` | Use observed events and assignments only. A later completion, terminal outcome, or staff assignment can give away the next step or time remaining. For work still in progress, derive elapsed time from the recorded start and the cutoff. |
| `case_id`, `event_id`, `source_event_id`, `source_order`, `event_index`, `suspected_duplicate` | Use IDs for joins and ordering fields for sequence construction. Derive feature positions and counts from the observed prefix. The duplicate flag is a batch audit field that can compare rows beyond what a predictor has seen. |
| Final status, terminal timestamps, final event or offer counts, total turnaround time | Reserve full-case values for labels or retrospective reporting. To predict next activity or remaining turnaround time, use later events to build the target and calculate inputs only from the prefix. |

For example, a prediction immediately after `O_Create Offer` should leave the historical `accepted` flag out of its inputs. A later `O_Accepted` event can enter the feature history once it is visible to the predictor.

Use the same cutoff rules for training and live prediction. [Model design and evaluation](ML_DESIGN.md)

