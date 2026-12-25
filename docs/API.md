# API contract
Implemented: GET /health returns status and service name (`workflowiq-api`). This is a liveness endpoint, not dependency readiness.
Proposed routes (not implemented): GET /api/v1/processes, GET /api/v1/processes/{id}/variants, POST /api/v1/predictions, POST /api/v1/simulations, POST /api/v1/optimizations. Define request/response schemas after data audit. Long-running simulations should use asynchronous jobs. Authentication and authorization are required before external deployment.

Proposed loan-specific routes: GET /api/v1/loans, GET /api/v1/loans/{id}, GET /api/v1/analytics/bottlenecks. These are not implemented.


## Internal report-backed analytics (phases 1 and 2)

Use an approved, published run from the [process mining report contract](PROCESS_MINING_HANDOFF.md).
Keep report loading off the training path. A run identifier must resolve through a server-managed
registry, never a user-supplied filesystem path.

| GET route | Source within the approved run | Status |
|---|---|---|
| /api/v1/process-mining/runs | Operator-configured run IDs | Implemented |
| /api/v1/process-mining/runs/{run_id}/summary | discovery_summary.json, models/model_summary.json, conformance/conformance_summary.json (allowlisted fields only) | Implemented |
| /api/v1/process-mining/runs/{run_id}/activities | activity_statistics.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/variants | process_variants.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/bottlenecks | bottleneck_candidates.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/transitions | transition_statistics.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/lifecycle | lifecycle_statistics.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/rework | application_repeats.csv or work_schedule_repeats.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/impact | operational_impact.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/impact/by-outcome | impact_by_outcome.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/resource-summary | activity_resources.csv only | Implemented |
| /api/v1/process-mining/runs/{run_id}/conformance | conformance/conformance_by_outcome.csv only | Implemented |
| /api/v1/process-mining/runs/{run_id}/resource-handoffs | resource_handoffs.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/deviations | conformance/deviation_patterns.csv | Implemented |
| /api/v1/process-mining/runs/{run_id}/metadata | Allowlisted manifest metadata | Implemented |
| /api/v1/process-mining/runs/{run_id}/visuals | Named visualization inventory | Implemented |
| /api/v1/process-mining/runs/{run_id}/visuals/{visual_id} | Allowlisted, sanitized SVG output | Implemented |

The implemented routes expose aggregates and static sanitized visualizations only. Agree on how to
map the earlier proposed process and bottleneck routes before implementation. Return run ID,
contract version, metric scope, units and typed values (blank optional CSV fields become
JSON null). Paginate large variant lists, apply authorization and small-cohort disclosure
controls, and distinguish missing/no observations from numeric zero. Verify selected report
sizes and SHA-256 against a trusted manifest, reject unexpected versions and files, and fail
closed for corrupt bundles. The manifest is not a signature; the registry and storage must be
access controlled. Do not expose local paths, raw keys, individual resource identifiers or
case-level conformance by default. SVGs require safe serving/sanitization; don't inject
untrusted XML into the page. Test invalid run IDs, path traversal, malformed data, authorization
and pagination before publishing endpoints.

### Configure and test locally (PowerShell)

The API is disabled unless a server operator explicitly selects approved run IDs and configures
a strong bearer token. No arbitrary filesystem discovery or client-provided paths are accepted.
The generated reports remain local files, and the service does not import PM4Py or rerun mining.

From the repository root, after the validated pipeline run:

```powershell
$env:WORKFLOWIQ_REPORT_ROOT = "artifacts/reports"
$env:WORKFLOWIQ_REPORT_RUNS = "process_mining-run-004"
$env:WORKFLOWIQ_ANALYTICS_TOKEN = python -c "import secrets; print(secrets.token_urlsafe(32))"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Multiple approved runs can be configured as a comma-separated list. The registry lists configured
IDs, not a guarantee that every report in each run is available. Set these variables in the
process environment; the application does not automatically load the repository's .env file.
Keep the token private. In Swagger at http://127.0.0.1:8000/docs use **Authorize** with the
token value, without the Bearer prefix. Alternatively, set the same environment token in a
second terminal from your secure local configuration and use:

```powershell
$headers = @{ Authorization = "Bearer $env:WORKFLOWIQ_ANALYTICS_TOKEN" }
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/process-mining/runs" -Headers $headers
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/process-mining/runs/process_mining-run-004/summary" -Headers $headers
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/process-mining/runs/process_mining-run-004/bottlenecks?offset=0&limit=10" -Headers $headers
```

The API validates manifest version, exact declared inventory, per-file metadata, selected
report size and SHA-256 over the exact bytes consumed. It validates selected report fields,
checks selected summary-count relationships and rejects symlinked report paths.
This is **not** a complete audit of every artifact on each request. The trusted operator
must keep the report root, manifest and artifacts immutable and access controlled; SHA-256
against an editable manifest is not authentication. Manifest reads are limited to 256 KiB
and selected report reads to 8 MiB, except process_variants.csv (32 MiB). No generated artifacts or secrets belong in Git.

Summary fields retain their original units: durations ending in _hours are elapsed hours,
_days denotes days,
_pct denotes percentages, fitness and model precision are fractions. Tables retain report
order, support offset (default 0) and limit (default 50, maximum 100), and remove rows with
case support below 10 before pagination. Total is the count of remaining rows, not cases.
This provisional threshold is one internal disclosure control, not a privacy guarantee;
aggregate summaries are available only to authorized internal operators.
The resource endpoint exposes activity-level counts, not individual resource IDs; conformance
exposes outcome aggregates, not case records. These endpoints use the source file ordering
unless an explicit variant sort is requested.

### Phase 2 data and visualization contracts

- Variants: filter by the optional exact observed activity name (case-sensitive), e.g.
  `?activity=A_Validating&sort=case_count_desc&limit=10`. Sort accepts report_order (default),
  case_count_desc and case_count_asc. Filtering and support checks precede pagination.
  Percentage remains relative to all observed cases, not just the visible subset.
- Rework: `?kind=application` (default) or `?kind=work_schedule`. Repeated cases with
  nonzero support below 10 are omitted. Repeated schedules are candidates for rework, not
  counts of individual lifecycle records or proof of unnecessary work.
- Impact: `/impact` returns decision-bounded cohorts; `/impact/by-outcome` returns completed
  outcome strata. Both optionally accept an exact feature name. Cohort TAT statistics (days)
  are null when fewer than 10 TAT observations exist; cancellation rate is null when fewer
  than 10 completed cases exist. Outcome statistics are hours. Counts of outcomes within
  a supported cohort can still be small; these are internal aggregate reports, not an
  anonymization guarantee. Observational associations are not causal effects.
- Resource handoffs: only adjacent-event resource-ID change aggregates with comparable-case
  support >= 10 and either zero or at least 10 handoff cases. The handoff rate is a fraction
  of comparable transitions expressed as a percentage, not human workload/utilization.
  handoff_durations.csv is deliberately not exposed: its duration groups lack distinct-case
  support, so transition_count cannot be used as a proxy for this disclosure rule.
- Deviations: only held-out patterns with at least 10 distinct cases. The returned count
  is the number of supported patterns, not all 55 non-fitting cases or regulatory violations.
- Metadata and visual inventory: expose only run identity, contract version, approved
  visualization IDs, report inventory count and support threshold. They do not promise
  that each artifact has been read and verified already.
- Visuals: supported IDs are frequency-dfg, performance-dfg, application-dfg, lifecycle-dfg,
  application-bpmn, application-petri-net and application-process-tree. The original bytes
  are SHA-256 verified before a restricted Graphviz SVG parser removes the known external
  DTD, rejects other DTDs/entities/processing instructions and unsupported or active elements
  or attributes, and reserializes static markup. Responses use image/svg+xml, no-store,
  nosniff and a restrictive CSP sandbox. The response bytes are sanitized, not the original
  checksum bytes. Never use untrusted inline XML; fetch with the token into an image blob
  rather than putting credentials in a URL. The SVG is an internal aggregate model/map and
  can contain rare transitions. It is not covered by per-row small-cohort filtering.

Phase 2 example requests (using the same authorized PowerShell session):

```powershell
$base = "http://127.0.0.1:8000/api/v1/process-mining/runs/process_mining-run-004"
Invoke-RestMethod -Uri "$base/variants?offset=0&limit=10" -Headers $headers
Invoke-RestMethod -Uri "$base/rework?kind=work_schedule" -Headers $headers
Invoke-RestMethod -Uri "$base/impact/by-outcome" -Headers $headers
Invoke-RestMethod -Uri "$base/resource-handoffs" -Headers $headers
Invoke-RestMethod -Uri "$base/deviations" -Headers $headers
Invoke-RestMethod -Uri "$base/metadata" -Headers $headers
Invoke-WebRequest -Uri "$base/visuals/application-bpmn" -Headers $headers -OutFile "$env:TEMP\workflowiq-application-bpmn.svg"
```

Do not commit the downloaded visualization or token. The read-only API does not train models,
execute simulations, generate graphs on demand or expose individual records.

| HTTP status | Meaning |
|---|---|
| 200 | Selected approved report successfully read |
| 401 | Missing or invalid bearer credential |
| 404 | Unapproved run, unknown visual ID or unimplemented route |
| 409 | Approved manifest/report missing or invalid |
| 422 | Invalid pagination input |
| 503 | Analytics not configured |

A shared development token is not production identity or role-based authorization. Do not
publish this service externally until TLS, individual identity, authorization, appropriate
disclosure rules and deployment security are implemented. Prediction, simulation, handoff duration groups with distinct-case support, individual
identity and production authorization remain separate future work. No training or operational actions are available through these routes.
