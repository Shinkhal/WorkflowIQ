# WorkflowIQ team assignments

Use this page to find your first task, the work you own later, and what the next member needs from you. Role labels match the three AIML and two BDA positions in the team.

| Role | First assignment | Next assignment | Main handoff |
|---|---|---|---|
| BDA 1 | Ingest and validate BPI Challenge 2017 | Harden batch ingestion and build Kafka/Spark historical replay | Event Parquet, validation report and replay runbook |
| BDA 2 | Agree on the event schema with BDA 1 and draft the case-table schema | Build curated tables, automate batch runs and coordinate replay compatibility | Event and case tables, data dictionary and orchestration instructions |
| AIML 1 | Audit activity names and draft terminal-state and turnaround-time definitions | Discover variants, analyze bottlenecks and implement deviation checks | Metric definitions, process map and dashboard-ready summaries |
| AIML 2 | Specify prediction targets, chronological splits and simple baselines | Build prefix features, train models and evaluate held-out cases | Reproducible baseline and model metrics, plus prediction interface |
| AIML 3 | Define simulation inputs, measurable durations and assumptions | Fit a simulation baseline and compare feasible resource scenarios | Calibration results and scenario comparison with assumptions |

## Week 1 assignments

### BDA 1 — Ingestion and validation

1. Use the files already staged for the team in `data/raw/`. Read the loan events from `BPI Challenge 2017.xes.gz` or the extracted XES. Use `DATA.xml` as the source metadata.
2. Add the parser under `bigdata/ingestion/`. Follow the [event contract](DATA_CONTRACT.md) for field names, stable identifiers and timestamp tie-breaking. Preserve repeated activities and available offer IDs.
3. Reconcile source trace and event counts with the metadata. Report IDs, activities or timestamps with invalid or missing values, suspected duplicates, timestamp bounds, and any event-count differences between source and output.
4. Write `data/processed/events.parquet`. Reopen it to verify schema, row count and unique case count. Document dependencies, the exact command from the repo root and a sample validation summary.

**Ready to hand off when** a teammate can regenerate the Parquet with one documented command and explain all count differences from the report.

### BDA 2 — Data schema and warehouse plan

1. Review the XES-to-Parquet field mapping with BDA 1 and document types, nullability, and sample records.
2. Draft the case table with one row per application and join it through `case_id`. Mark outcome and duration fields as retrospective. Record the proposed cutoff semantics with AIML 1.
3. Document how curated tables will be regenerated and checked. Once the first Parquet is available, verify required columns and case/event totals using a separate read.

**Ready to hand off when** the model and dashboard owners can identify the tables, keys and legal joins from the data dictionary.

### AIML 1 — Process and metric definitions

1. Inventory recorded application, offer and work activity labels from the first audit. Propose terminal events at the application level and review ambiguous traces with BDA 1.
2. Define the start event, terminal event, observation cutoff and handling of open cases. Specify the denominators for throughput and rework and the timestamp pairs used for transition delays.
3. Plan the first directly-follows map and variant summary, with a small trace that demonstrates the metrics.

**Ready to hand off when** AIML 2 can derive labels and AIML 3 can identify usable timing measurements from the definitions.

### AIML 2 — Prediction design

1. Define next activity and remaining TAT at a specific observed prefix. Document which cases and prefixes qualify for each target.
2. Define a chronological case-level split and the treatment of open cases for remaining TAT. Record how each feature is restricted to information available at the prediction cutoff.
3. Specify the most-frequent activity and median remaining-time baselines and their evaluation metrics. Write down example input and output records for the prediction interface.

**Ready to hand off when** a teammate can reproduce the split and target logic from the written design.

### AIML 3 — Simulation design

1. Identify routing probabilities, observed delays, resource fields and lifecycle pairs needed for a simulation. Use the Week 1 audit to record which inputs can be estimated and which need explicit assumptions.
2. Define a baseline scenario and a comparison KPI set covering throughput and turnaround time. Specify how to compare modeled and historical distributions.
3. Draft one staffing or routing scenario with explicit capacity constraints and an expected output table.

**Ready to hand off when** the modeling inputs, assumptions and baseline comparison are documented for implementation.

## Integration and review

- BDA 1 and BDA 2 agree on the event schema before batch and replay write to downstream consumers. Validate replay counts and deduplication using stable event IDs.
- AIML 1 reviews the case outcome and metric definitions used by the dashboard. AIML 2 reviews feature availability and compares held-out scores with the baselines. AIML 3 documents simulation assumptions in the scenario output.
- Everyone shares API integration, UI, tests, and documentation. At the Week 1 checkpoint, assign a named reviewer for each next handoff.
- Each PR includes the relevant roadmap deliverable, reproduction steps, evidence of verification and any input it still depends on. See [contribution guidelines](../CONTRIBUTING.md).

See the [eight-week roadmap](ROADMAP.md) for delivery order and project-wide exit criteria.


## Current implementation checkpoint — 24 December 2026

The offline ingestion/curation and AIML 1 process-mining deliverables have been exercised on
the full BPI 2017 corpus. This checkpoint does not imply all work in Weeks 1–4 is complete.
See [process mining handoff](PROCESS_MINING_HANDOFF.md) for the verified run, report contract,
metrics and exact downstream boundaries.

| Role | Next actionable work | Acceptance criteria |
|---|---|---|
| AIML 1 | Complete PR review, CI and merge; support metric interpretation and report-backed API/UI integration | A fresh checkout runs the tests and documented pipeline; contract and provenance verified; metric limitations visible in the UI |
| AIML 2 | Build point-in-time prefix/target generator, then simple next-activity and remaining-TAT baselines | Tests cover no future data, disjoint chronological splits, label maturity, open/ambiguous handling; report held-out scores by prefix length and baseline comparison |
| AIML 3 | Investigate valid lifecycle pairing, calibrate arrivals/routing/durations, run SimPy baseline before OR-Tools scenarios | Traceable training-only estimates; explicit missing-capacity assumptions; held-out throughput, outcome mix and TAT comparison; feasible scenario with uncertainty |
| BDA 1 | Implement Kafka producer and Spark historical replay consumer using stable event identity/order | Bounded replay matches batch counts, handles duplicates and restarts; document Kafka/Spark runbook |
| BDA 2 | Maintain schema and snapshot compatibility; automate curated generation, SQL checks and publication | Reconciled outputs, reproducible orchestration and manifest-aware handoff; verify replay compatibility with BDA 1 |
| All | Implement authenticated report API and dashboard; integrate prediction and simulation when independently validated | Contract tests; documented error handling; no leakage of restricted identifiers; reproducible integrated demo |

Develop dependent work against the reviewed report/data contract; keep work on focused branches
until prerequisite PRs have merged. Do not commit datasets, generated reports, resource keys
or individual case/resource records. Avoid changing common schema or outcome definitions without
a coordinated migration. Save experiment configuration and aggregate evidence in each PR.
