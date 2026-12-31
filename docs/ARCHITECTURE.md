# Architecture

## Implemented offline path

```mermaid
flowchart TD
  A[Raw XES and DATA.xml] --> B[Validated ingestion]
  B --> C[Curated Parquet snapshot]
  C --> D[SQL verification and offline replay reconciliation]
  C --> E[Retrospective process mining]
  C --> F[Decision-bounded traces]
  F --> G[Application-state discovery]
  G --> H[Chronological held-out conformance]
  F --> H
  E --> I[Validated report bundle and manifest]
  H --> I
  F -. planned .-> J[Prefix feature engineering and prediction]
  F -. planned .-> K[Simulation calibration]
  K -. planned .-> L[Constraint-based optimization]
  I --> M[Internal FastAPI aggregate endpoints]
  J -. planned .-> M
  L -. planned .-> M
  M --> N[Next.js report-backed dashboard]
  N -. planned .-> O[Loan case explorer, predictions, simulation]
```

The offline data path publishes immutable Parquet snapshots after PyArrow readback and count
reconciliation. Optional local DuckDB checks, snapshot queries and bounded replay reconciliation
use the same data contract; this is not distributed streaming. See the
[BDA 2 handoff](BDA2_HANDOFF.md).

The process-mining pipeline stages seven offline analysis modules, validates report inventory,
CSV/JSON fields, XML roots and selected count relationships, records a manifest and publishes a
new output directory only on success. Structured models use application-state events before
the decision endpoint; retrospective analytics can include events after that endpoint.
See the [process mining handoff](PROCESS_MINING_HANDOFF.md) for exact input and output boundaries.
The backend exposes liveness and opt-in, token-protected aggregate analytics and static sanitized visualizations from approved local report bundles. It does not execute the pipeline. A Next.js frontend in `frontend/` consumes those aggregates through a server-side token proxy with explicit scope, unit and disclosure labeling; loan case exploration, prediction and simulation views remain planned. See [API configuration](API.md#internal-report-backed-analytics-phases-1-and-2) and [frontend setup](../frontend/README.md).

## Planned integration

Kafka historical replay and Spark Structured Streaming follow the batch contract, with event
deduplication, bounded reconciliation and restart handling. Hive and Airflow are planned, not
configured; HDFS is not required by the current local implementation.
Prediction consumes observed prefixes; simulation consumes separately calibrated routing and
duration distributions. Optimization consumes explicit capacity and cost assumptions and is
evaluated against simulation baselines. PostgreSQL is planned for application metadata; Redis
is optional. Use versioned schemas and artifact registries; avoid coupling model training to
HTTP requests. The dashboard serves loan operations analytics only. Prediction and optimization
outputs are advisory, not credit decisions. See [loan domain](LOAN_DOMAIN.md) and
[API proposals](API.md).
