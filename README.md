# WorkflowIQ
### Intelligent Loan Workflow Analytics, Prediction and Optimization

WorkflowIQ is a platform for banking and financial services focused on loan application operations. It discovers actual loan workflows from event logs, predicts next activities and remaining turnaround time (TAT), detects delays and rework, and evaluates operational improvements through simulation and optimization.

**Status:** Validated XES ingestion and offline curated analytical snapshots implemented. Process discovery, models, distributed processing, replay, simulation and UI remain upcoming.

## Start here for team members

Open [team assignments](docs/TEAM_TASKS.md) for your first task and handoff. Check the [eight-week roadmap](docs/ROADMAP.md) for dependencies and milestone exit criteria.

## Planned capabilities
- Loan workflow discovery and conformance checking
- Next activity, remaining TAT and configurable SLA risk prediction
- Bottleneck and resource analytics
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
| frontend | Planned Next.js dashboard |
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
python -m pip install -r requirements/dev.txt
cp .env.example .env
python -m uvicorn backend.app.main:app --reload
```
On Windows PowerShell, call the virtual environment's Python directly. This also works when script activation is restricted.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements/dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Open http://127.0.0.1:8000/docs or http://127.0.0.1:8000/health.

```bash
python -m pytest
python -m ruff check .
```

Optional local database and cache: `docker compose up -d`. The starter API does not depend on these services.

## Dataset
[BPI Challenge 2017](https://data.4tu.nl/articles/dataset/BPI_Challenge_2017/12696884) is the proposed primary event log. Download it separately into `data/raw/`. See the [dataset notes](docs/DATASET.md), [ingestion instructions](docs/BPI2017_INGESTION.md) and [local batch command](docs/CURATED_DATA.md#run-the-local-batch) for regenerating the curated snapshot. Do not commit raw data or trained artifacts.

## Documentation
- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [BDA 2 warehouse, replay and handoff](docs/BDA2_HANDOFF.md)
- [ML evaluation](docs/ML_DESIGN.md)
- [Eight-week roadmap](docs/ROADMAP.md)
- [Team assignments and Week 1 tasks](docs/TEAM_TASKS.md)
- [Contributing](CONTRIBUTING.md)

## Scope
WorkflowIQ supports loan operations managers and process analysts. It does not score creditworthiness, approve or reject loans, detect financial fraud, manage repayments or replace core banking systems. Historical case outcomes may be used for retrospective analytics, not lending decisions.

See [loan domain and scope](docs/LOAN_DOMAIN.md).

P0: offline discovery, analytics and predictive baselines. P1: streaming, simulation and optimization. P2: advanced models and agentic assistant. Dataset feasibility must be confirmed before finalizing features.

