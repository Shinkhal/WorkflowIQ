# ProcessIQ
### Predictive Business Process Intelligence and Optimization

ProcessIQ is a PGCP-AI capstone platform for discovering business workflows from event logs, predicting future activities and completion times, and evaluating operational improvements through simulation and optimization.

**Status:** Initial scaffold; models and data pipelines are not implemented yet.

## Planned capabilities
- Process discovery and conformance checking
- Next activity and remaining-time prediction
- Bottleneck and resource analytics
- Discrete-event simulation and resource optimization
- Streaming predictive monitoring
- Evidence-backed AI recommendations (stretch goal)

## Architecture
```mermaid
flowchart TD
 A[Historical XES / Event stream] --> B[Data engineering]
 B --> C[Curated Parquet]
 C --> D[Process mining]
 C --> E[Predictive models]
 C --> F[Simulation and optimization]
 D --> G[FastAPI]
 E --> G
 F --> G
 G --> H[Web dashboard]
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
On Windows PowerShell use `.\.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env`.

Open http://127.0.0.1:8000/docs or http://127.0.0.1:8000/health.

```bash
python -m pytest
python -m ruff check .
```

Optional local database and cache: `docker compose up -d`. The starter API does not depend on these services.

## Dataset
[BPI Challenge 2017](https://data.4tu.nl/articles/dataset/BPI_Challenge_2017/12696884) is the proposed primary event log. Download it separately into `data/raw/`. See [dataset notes](docs/DATASET.md). Do not commit raw data or trained artifacts.

## Documentation
- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Data contract](docs/DATA_CONTRACT.md)
- [ML evaluation](docs/ML_DESIGN.md)
- [Roadmap and ownership](docs/ROADMAP.md)
- [Contributing](CONTRIBUTING.md)

## Scope
P0: offline discovery, analytics and predictive baselines. P1: streaming, simulation and optimization. P2: advanced models and agentic assistant. Dataset feasibility must be confirmed before finalizing features.
