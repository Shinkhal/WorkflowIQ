# Model design and evaluation
Use chronological case-level train/validation/test splits; prevent case prefixes crossing splits. Fit encoders and scalers on training data only. Generate features from observed prefixes, never final outcomes or future events. Compare most-frequent next activity and median remaining time baselines with classical ML, LSTM and Transformer candidates. Report macro F1, accuracy, MAE and RMSE by prefix length. Evaluate conformance using fitness and precision; deviations are not necessarily errors. Validate simulation against held-out duration and throughput distributions; report uncertainty and assumptions. No performance targets are claimed before experiments.

Loan-specific targets: next recorded activity (including a terminal marker if defined), remaining TAT and optional configured SLA breach risk. Exclude or explicitly model censored cases for remaining-time training. Evaluate by prefix length and case outcome; predictions must not determine credit eligibility.


## Prediction input boundary

Use `prediction_events.parquet` from the curated snapshot, not the raw or retrospective clean table.
Link a case to retrospective labels only when constructing supervised targets. Use the recorded
activity as the next-activity target; for completed cases stop at the verified terminal event
and do not predict post-decision housekeeping. Open cases may supply observed next-activity
pairs but must not supply end tokens or remaining-time targets. Ambiguous cases are excluded.
Case IDs and event positions are join/order keys rather than model inputs. Derive features only
from observations in each prefix. Fit all preprocessing on training cases only, and ensure
training labels mature before the validation time cutoff. See [case semantics](CURATED_DATA.md).


## Implemented process discovery and conformance

See [process mining handoff](PROCESS_MINING_HANDOFF.md) for the observed chronological split,
held-out token-replay fitness and precision, model exports and provenance checks. The discovered
model uses only decision-bounded A_* application-state traces from completed training cases.
Conformance is separate from supervised prediction: it measures agreement with a historical
process model, not accuracy of predicted next activities, SLA risk or remaining TAT. Do not tune
the process model against the held-out test cases and then present that same test as independent
validation. Future predictive work must define its own train/validation/test boundaries and
record split membership and label maturity.
