# API contract
Implemented: GET /health returns status and service name (`workflowiq-api`). This is a liveness endpoint, not dependency readiness.
Proposed routes (not implemented): GET /api/v1/processes, GET /api/v1/processes/{id}/variants, POST /api/v1/predictions, POST /api/v1/simulations, POST /api/v1/optimizations. Define request/response schemas after data audit. Long-running simulations should use asynchronous jobs. Authentication and authorization are required before external deployment.

Proposed loan-specific routes: GET /api/v1/loans, GET /api/v1/loans/{id}, GET /api/v1/analytics/bottlenecks. These are not implemented.


## Proposed report-backed analytics integration (not implemented)

Use an approved, published run from the [process mining report contract](PROCESS_MINING_HANDOFF.md).
Keep report loading off the training path. A run identifier must resolve through a server-managed
registry, never a user-supplied filesystem path.

| Proposed GET route | Source within the approved run |
|---|---|
| /api/v1/process-mining/runs/{run_id}/summary | discovery_summary.json, models/model_summary.json, conformance/conformance_summary.json (allowlisted fields only) |
| /api/v1/process-mining/runs/{run_id}/activities | activity_statistics.csv |
| /api/v1/process-mining/runs/{run_id}/variants | process_variants.csv |
| /api/v1/process-mining/runs/{run_id}/bottlenecks | bottleneck_candidates.csv |
| /api/v1/process-mining/runs/{run_id}/rework | application_repeats.csv, work_schedule_repeats.csv |
| /api/v1/process-mining/runs/{run_id}/impact | operational_impact.csv, impact_by_outcome.csv |
| /api/v1/process-mining/runs/{run_id}/resource-summary | activity_resources.csv, resource_handoffs.csv, handoff_durations.csv |
| /api/v1/process-mining/runs/{run_id}/conformance | conformance/conformance_by_outcome.csv, conformance/deviation_patterns.csv |
| /api/v1/process-mining/runs/{run_id}/visuals/{visual_id} | allowlisted, sanitized SVG outputs |

These are design proposals for the backend/UI team, not existing routes. Agree on how to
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
