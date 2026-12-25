# Offline process mining: results, report contract and team handoff

## Status and objective

The implemented AIML 1 pipeline reconstructs observed loan workflows, identifies candidates for
delay/rework investigation and evaluates how well a historical application-state process model
describes later completed applications. It does not predict an individual case's next activity
or remaining time, infer actual worker utilization, optimize staffing, or make lending decisions.

The full dataset run `process_mining-run-004` was reported successfully published on
24 December 2026 against `curated-v1-batch-001`. The run manifest reports contract version
`1.0` and 29 report files (30 files including the manifest). The figures below are the locally
observed full-dataset results from the discovery, diagnostics and held-out conformance runs on
that snapshot, not a new independent audit of every run-004 file.

## Reproduce the offline pipeline

From the repository root using Python 3.11 (the CI version), install the dependencies:

```powershell
python -m pip install -r requirements/dev.txt -r requirements/bda2.txt -r requirements/process-mining.txt
dot -V
python -m ruff check .
python -m pytest -q
```

Install Graphviz separately if `dot` is missing; make its executable available on PATH.
Generate and validate the curated data using the [batch instructions](CURATED_DATA.md#run-the-local-batch).
Use the team's existing scoped resource key from its secret store. Never commit it or generate
a replacement for linked snapshots/replay without coordinating the key version.

```powershell
python -m bigdata.quality.validate_snapshot --snapshot data/processed/curated-v1-batch-001
python -m aiml.process_mining.pipeline --snapshot data/processed/curated-v1-batch-001 --output artifacts/reports/process_mining-run-005 --min-cases 100 --noise-threshold 0.1
$manifest = Get-Content artifacts/reports/process_mining-run-005/run_manifest.json | ConvertFrom-Json
$manifest.report_contract_version
$manifest.output_file_count
```

Choose an unused output directory (including for repeated successful runs). The pipeline rejects
an existing output. A failed run should not publish a partial report directory. Check the
manifest: contract `1.0`, count `29`, input/output file sizes and SHA-256, configuration,
software versions, source-file hashes, and UTC generation timestamp. The manifest excludes
itself from the output inventory. Input changes during pipeline execution are rejected.
Hashes support integrity checks and comparison, not authentication or guaranteed byte-identical
regeneration; export identifiers, software versions and timestamps can vary. Retain the Git
commit and environment alongside the manifest for experiment tracking.

## Data inputs and analysis boundaries

| Input | Purpose |
|---|---|
| clean_events.parquet | Retrospective frequency/performance DFG, variants, lifecycle and resource analysis; retains post-decision work |
| prediction_events.parquet | Decision-bounded observations for impact features and application-state model discovery/replay; excludes ambiguous cases |
| case_summary.parquet | Authoritative case outcomes, creation and decision timestamps, retrospective TAT and split membership |

See [curated semantics](CURATED_DATA.md#case-semantics-and-prediction-boundary) for the
definition of the decision endpoint. An application may end in A_Pending, A_Denied or
A_Cancelled; pending is a successful decision endpoint under the project convention, not proof
of disbursement. A_Complete and A_Accepted are intermediate states. Open cases are censored,
and ambiguous cases must not supply supervised labels. Order observed events by event_index,
rather than relying on timestamp ordering alone.

```mermaid
flowchart TD
  S[Validated curated snapshot] --> D[Discovery: activity, variant and transition statistics]
  S --> V[Visualization: four DFG views]
  S --> B[Diagnosis: repeat and elapsed-gap candidates]
  S --> I[Impact: decision-bounded feature cohorts]
  S --> R[Recorded resource analysis]
  S --> T[Chronological completed-case split]
  T --> M[Training A-state traces: Inductive Miner]
  T --> H[Held-out A-state traces: token replay]
  M --> H
  D --> P[Report validation]
  V --> P
  B --> P
  I --> P
  R --> P
  M --> P
  H --> P
  P --> Q[Manifest and atomic directory publication]
```

## Verified baseline results

| Metric | Observed |
|---|---:|
| Cases | 31,509 |
| Accepted events | 1,202,267 |
| Rejected events | 0 |
| Prediction events | 1,147,240 |
| Activities / lifecycle transitions | 26 / 7 |
| Full-log variants | 15,930 |
| Unique directly-follows transitions | 178 |
| Total adjacent transitions | 1,170,758 |
| Mean events per case | 38.16 |
| Recorded resource identifiers | 149 |
| Pending / cancelled / denied endpoints | 17,228 / 10,431 / 3,751 |
| Open / ambiguous | 98 / 1 |

### Structured process discovery

The Inductive Miner uses the training application-state projection (A_*) of pre-decision
events, with noise threshold 0.1. The cutoff is selected at the 70% position of valid
case starts (including open cases), sorted by start time and case ID. Training cases both
start and reach their endpoint before the cutoff. Test cases start at or after it and have
a verified endpoint. Cases spanning the cutoff are excluded; open and ambiguous cases are
not used for this completed-case conformance evaluation.

| Split / model | Observed |
|---|---:|
| Cutoff UTC | 2016-09-16T15:03:25.813000+00:00 |
| Eligible completed cases | 31,410 |
| Training cases | 19,630 |
| Held-out test cases | 9,355 |
| Excluded crossing cases | 2,425 |
| Training application events | 148,107 |
| Petri net places / transitions / arcs | 11 / 16 / 32 |
| Visible / silent transitions | 10 / 6 |

The model metadata binds the three snapshot inputs, canonical training/test membership
digests and saved PNML hash. Standalone replay checks these before evaluation; regenerate
older model bundles lacking the required provenance. Identical input bytes can be relocated.
Exported process tree, Petri net and BPMN represent the application-state model, not the
entire A_/O_/W_ lifecycle log.

| Held-out replay metric | Observed |
|---|---:|
| Fitting cases | 9,300 of 9,355 |
| Fitting case rate | 99.41% |
| Non-fitting cases | 55 |
| Average trace fitness | 0.99904 |
| Log fitness | 0.99950 |
| Precision | 0.90791 |
| Missing / remaining replay tokens | 55 / 55 |

53 held-out traces lacked A_Complete; the other two observed deviation patterns included
consecutive A_Incomplete states. These are deviations from the mined historical model,
not proven procedural violations, fraud or predictive errors. High fitness is not a claim of
future predictive accuracy, and precision is not classifier precision.

### Operational investigation priorities

- Offer follow-up to cancellation: 8,539 cases with median adjacent-event elapsed gap of
  640.93 hours (26.71 days). Offer sent by mail/online directly to cancellation: 546 cases
  with median gap 736.20 hours. These may reflect customer response/expiry policy or other
  factors; logs alone do not identify the cause.
- Repeated application validation: 11,669 of 21,870 affected cases (53.36%) had multiple
  A_Validating occurrences. Repeated A_Incomplete: 5,686 of 15,003 affected cases (37.90%).
  W_Validate application schedule repeats affect 11,739 of 21,870 cases (53.68%);
  counting schedule events separately avoids interpreting every lifecycle row as rework.
- Among cases reaching A_Pending, median TAT was 12.84 days for one validation and
  16.73 days for two or more; the corresponding incomplete cohorts were 14.58 and 20.94
  days. These are retrospective associations, not estimated treatment effects. Outcome
  stratification reduces one source of confounding but cannot establish causation.
- W_Call after offers self-transitions recorded 48,926 resource-ID changes across
  115,569 comparable transitions (42.33%); this is a candidate for investigation, not
  confirmed person-to-person handoffs.
- Bottleneck candidates use a minimum support of 100 distinct cases by default, rank
  observed elapsed gaps, and include aggregate elapsed hours; overlapping gaps across cases
  do not represent additive waiting time or labor cost. Resource event counts do not establish
  working hours, utilization, headcount, service duration or available staffing.

## Report contract v1.0

The executable definitions of exact ordered CSV columns, data types, nullable fields, required
JSON keys and XML roots live in [report_contract.py](../aiml/process_mining/report_contract.py).
Validation checks the exact inventory and selected reconciliation invariants, not full XML
schema semantics or all possible analytical invariants. The 29 required outputs are:

| Group | Files | Consumers |
|---|---|---|
| Discovery | discovery_summary.json, activity_statistics.csv, process_variants.csv, transition_statistics.csv | UI, AIML 1 |
| DFG views | frequency_dfg.svg, performance_dfg.svg, application_dfg.svg, lifecycle_dfg.svg | UI, AIML 1 |
| Diagnosis | bottleneck_candidates.csv, application_repeats.csv, work_schedule_repeats.csv, lifecycle_statistics.csv | UI, AIML 3 investigation |
| Impact | operational_impact.csv, impact_by_outcome.csv | UI, AIML 1/3 investigation |
| Resources | resource_workload.csv, activity_resources.csv, resource_handoffs.csv, handoff_durations.csv | Internal operational analysis |
| Model metadata | models/model_summary.json | AIML 1, UI |
| Model interchange | models/application_petri_net.pnml, models/application_process.bpmn, models/application_process_tree.ptml | AIML 1/3 |
| Model visuals | models/application_petri_net.svg, models/application_bpmn.svg, models/application_process_tree.svg | UI, AIML 1 |
| Conformance | conformance/conformance_summary.json, conformance/case_conformance.csv, conformance/conformance_by_outcome.csv, conformance/deviation_patterns.csv | AIML 1, authorized UI aggregates |

Plus `run_manifest.json` after validation. CSV durations explicitly distinguish hours/days
through column names, rates ending in _pct are percentages (0–100), and fitness/precision
are fractions (0–1). Blank optional values mean unavailable, not zero. For resource handoffs,
the denominator is comparable transitions with recorded resources, not the number of workers.
For repeat rates, the denominator is affected cases containing the activity.

All reports are internal by default. In particular, resource_workload.csv includes scoped
pseudonymous resource IDs and case_conformance.csv includes application IDs; do not expose
these as general dashboard data. Rare variants or small cohorts can also raise disclosure
risks. Agree on role-based access and suppression rules before external distribution. Never
commit raw/processed datasets, report artifacts or the resource key.

## Downstream implementation handoffs

### AIML 2: predictive monitoring

Use the same curated snapshot but construct a separate chronological train/validation/test
split appropriate for model selection. Generate supervised prefixes strictly from
`prediction_events.parquet`; join case summary only to construct targets. The next recorded
activity is observable only when a subsequent event exists; open traces must not yield false
end tokens or remaining-TAT labels. Remaining TAT uses the verified endpoint minus the prefix
timestamp. Fit vocabularies, imputers and scalers on training only. Ensure labels mature before
the next chronological boundary and record crossing/open/ambiguous exclusions. Avoid IDs,
full-case counts, eventual outcome and future timestamps as features.

Start with most-frequent next activity and median remaining-time baselines, then classical
ML and a sequence model if justified. Report macro F1, accuracy, MAE/RMSE and prefix-length
slices. Compare against holdout data only after model selection. Deliver a reproducible feature
builder, tests, split manifest, evaluation and a proposed inference schema. Do not use the
full-log report aggregates as fitted prediction features.

### AIML 3: simulation and optimization

Use reports to prioritize investigation, not as ready-made simulation parameters. Extract
chronologically split training-only arrival gaps and decision-bounded routes; use the
application model for control-flow reference, not a direct simulation of the full work and
offer activities. Investigate W_* lifecycle pairs, instance/offer ambiguity and concurrency
before estimating measurable service intervals. Report unmatched pairs and coverage.
Adjacent-event gaps are elapsed durations and cannot automatically be decomposed into waiting
and service time. Arrival processes, calendars, staffing capacity, costs and service-time
assumptions must be explicit where the dataset cannot establish them.

Calibrate a SimPy baseline first; compare held-out throughput, endpoint mix, median/p90 TAT and
other measurable distributions with matched observation windows and treatment of censoring.
Document seeds, repetitions and uncertainty. Then evaluate constrained staffing/routing
scenarios using OR-Tools as appropriate, testing feasibility and sensitivity under the same
baseline assumptions. Report KPI deltas and uncertainty as scenario estimates, never
guaranteed savings or decisions about loan eligibility. Deliver calibration scripts, scenario
configuration, baseline vs historical results, scenario comparison and documented limitations.

### Backend and frontend

Use published runs only, with the [API integration](API.md#internal-report-backed-analytics-phases-1-and-2).
Treat source data and individual records as restricted; begin with allowlisted aggregates.
Dashboard views should distinguish retrospective full-log, decision-bounded cohort and held-out
application-state model metrics. Include denominators and units, and clearly label fitness,
precision, elapsed gaps and rework candidates. Serve large tables through pagination.
The internal analytics endpoints expose approved-run summaries, activities, transitions, lifecycle statistics, supported variants, rework, decision-bounded impact, resource changes, supported deviations, outcome conformance and sanitized static process visualizations. The operational dashboard, individual authentication and model integration remain next implementation tasks.

### BDA 1 and BDA 2

Keep replay identities, event ordering, schema versions and resource pseudonym scope/key version
consistent with the batch contract. Build Kafka/Spark replay separately from the existing offline
reconciliation, validate bounded replay counts and restart/deduplication, and preserve decision-time
semantics. Supply immutable curated snapshots with validation evidence for each downstream run.
See [BDA 2 handoff](BDA2_HANDOFF.md).

## Review gate

Before merging AIML 1, run the full test suite and Ruff against the actual branch, ensure all
CI checks pass, confirm the full dataset run and report contract, and review the staged diff for
secrets, datasets and generated artifacts. The remaining predictive, simulation, streaming and API
work is tracked in [team assignments](TEAM_TASKS.md) and the [roadmap](ROADMAP.md); this handoff
does not mark those deliverables complete.
