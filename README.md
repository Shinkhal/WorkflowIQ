# WorkflowIQ
### Intelligent Loan Workflow Analytics, Prediction and Optimization

WorkflowIQ is a platform for banking and financial services focused on loan application operations. It discovers actual loan workflows from event logs, predicts next activities and remaining turnaround time (TAT), detects delays and rework, and evaluates operational improvements through simulation and optimization.

**Status:** Validated XES ingestion, curated analytical snapshots, local SQL checks and bounded offline replay reconciliation, and offline process mining are implemented. An opt-in internal report-backed analytics API exposes aggregates and sanitized static visualizations, and a Next.js dashboard renders those approved report runs. Predictive monitoring estimates next activity and remaining turnaround time from an observed event prefix. Distributed Kafka/Spark replay, simulation, optimization and the loan case explorer remain upcoming. See the [process mining handoff](docs/PROCESS_MINING_HANDOFF.md) for verified results and limitations.

## Start here for team members

Open [team assignments](docs/TEAM_TASKS.md) for your first task and handoff. Check the [eight-week roadmap](docs/ROADMAP.md) for dependencies and milestone exit criteria.

## Implemented offline capabilities
- Loan workflow discovery, variants, directly-follows maps and application-state conformance
- Bottleneck candidates, repeated activities, operational impact and recorded resource analytics
- Versioned report bundle with input, model and report provenance
- Next-activity and remaining-TAT models with held-out evaluation and an internal prediction UI

## Planned capabilities
- Configurable SLA risk prediction
- Discrete-event simulation and resource optimization
- Streaming predictive monitoring
- Evidence-backed AI recommendations (stretch goal)

## Architecture
```mermaid
flowchart TD
 A[Loan event logs / Kafka replay] --> B[Data engineering]
 B --> C[Curated Parquet]
 C --> D[Process mining]
 C --> E[Predictive models]
 C --> F[Simulation and optimization]
 D --> G[FastAPI]
 E --> G
 F --> G
 G --> H[Loan operations dashboard]
```

## Repository layout
| Directory | Purpose |
|---|---|
| backend | FastAPI application and API tests |
| frontend | Next.js dashboard for report-backed analytics and predictive monitoring |
| aiml | Process mining, feature engineering, models and evaluation |
| bigdata | Batch, streaming, warehouse and orchestration |
| simulation | Discrete-event simulation |
| optimization | Constraint-based optimization |
| agents | Optional evidence-backed assistant |
| data | Local dataset storage (ignored by Git) |
| artifacts | Local trained models and reports (ignored by Git) |
| infrastructure | Local service configuration |
| aiml/predictive_monitoring | Loan activity and TAT prediction |
| aiml/resource_analytics | Workload and bottleneck analytics |
| frontend/src/features/loans | Loan operations UI scaffold |
| docs | Requirements, architecture, roadmap and data contracts |

## Quick start
Use Python 3.11. From the repository root:
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements/dev.txt -r requirements/bda2.txt -r requirements/process-mining.txt
cp .env.example .env
python -m uvicorn backend.app.main:app --reload
```
On Windows PowerShell, call the virtual environment's Python directly. This also works when script activation is restricted.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt -r requirements/bda2.txt -r requirements/process-mining.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Open http://127.0.0.1:8000/docs or http://127.0.0.1:8000/health.

To run the report-backed dashboard, configure and start the frontend as described in [frontend/README.md](frontend/README.md):

```bash
cd frontend
npm install
cp .env.example .env.local
# set WORKFLOWIQ_ANALYTICS_TOKEN to the FastAPI token
npm run dev
```

```bash
python -m pytest
python -m ruff check .
```

Install Graphviz separately and ensure `dot -V` works before running the full process-mining tests or pipeline. Once the curated snapshot has been generated, run from the repository root (pick an unused output directory):

```powershell
python -m aiml.process_mining.pipeline --snapshot data/processed/curated-v1-batch-001 --output artifacts/reports/process_mining-run-001
```

See the [report bundle and handoff](docs/PROCESS_MINING_HANDOFF.md) for the full workflow. The reports are local artifacts. To serve selected aggregates through the opt-in internal API, see [API configuration](docs/API.md#configure-and-test-locally-powershell).

Optional local database and cache: `docker compose up -d`. The starter API does not depend on these services.

## Dataset
[BPI Challenge 2017](https://data.4tu.nl/articles/dataset/BPI_Challenge_2017/12696884) is the proposed primary event log. Download it separately into `data/raw/`. See the [dataset notes](docs/DATASET.md), [ingestion instructions](docs/BPI2017_INGESTION.md) and [local batch command](docs/CURATED_DATA.md#run-the-local-batch) for regenerating the curated snapshot. Do not commit raw data or trained artifacts.

## Documentation
- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [BDA 2 warehouse, replay and handoff](docs/BDA2_HANDOFF.md)
- [Process mining results and downstream handoff](docs/PROCESS_MINING_HANDOFF.md)
- [ML evaluation](docs/ML_DESIGN.md)
- [Eight-week roadmap](docs/ROADMAP.md)
- [Team assignments and Week 1 tasks](docs/TEAM_TASKS.md)
- [Contributing](CONTRIBUTING.md)

## Scope
WorkflowIQ supports loan operations managers and process analysts. It does not score creditworthiness, approve or reject loans, detect financial fraud, manage repayments or replace core banking systems. Historical case outcomes may be used for retrospective analytics, not lending decisions.

See [loan domain and scope](docs/LOAN_DOMAIN.md).

P0: offline discovery, analytics and predictive baselines. P1: streaming, simulation and optimization. P2: advanced models and agentic assistant. Dataset feasibility must be confirmed before finalizing features.

