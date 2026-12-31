# WorkflowIQ frontend

Next.js 16 (App Router, React 19, TypeScript, Tailwind CSS 4) dashboard for the
operator-approved process-mining report bundles exposed by the FastAPI backend.

The dashboard covers report-backed analytics and predictive monitoring:

- run overview and provenance
- process maps, variants, activities, transitions and lifecycle tables
- bottleneck candidates
- application and work-schedule repeat diagnostics
- decision-bounded impact cohorts and outcome strata
- chronological holdout conformance, model details, deviations and model visuals
- activity-level resource summaries and adjacent resource-change rates
- report metadata and approved visual catalog
- next-activity and remaining-time estimates for an entered event prefix
- roadmap placeholders for the loan case explorer and simulation/optimization

## Requirements

- Node.js 20.9 or newer (Node 24 is used locally)
- npm
- A running WorkflowIQ FastAPI service with analytics configured

## Setup

From the repository root, configure and start the backend in one terminal. Use
a token with at least 32 non-whitespace characters and an existing report run
that satisfies the report contract:

```bash
# Example bash environment; see docs/API.md for PowerShell
export WORKFLOWIQ_REPORT_ROOT=artifacts/reports
export WORKFLOWIQ_REPORT_RUNS=process_mining-run-004
export WORKFLOWIQ_ANALYTICS_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Keep that generated token value; the frontend needs the same value. Then from
the repository root:

```bash
cd frontend
npm ci
cp .env.example .env.local
# edit .env.local and set WORKFLOWIQ_ANALYTICS_TOKEN to the same token
npm run dev
```

Open http://127.0.0.1:3000. The backend variables are read from the process
environment and are not loaded automatically from the repository `.env` file.

### Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `WORKFLOWIQ_PREDICTION_MODEL_DIR` | FastAPI server env | Local trained model bundle for [predictive monitoring](../aiml/predictive_monitoring/README.md). |
| `WORKFLOWIQ_API_URL` | `frontend/.env.local` or frontend server env | FastAPI base URL used by the Next.js proxy. Defaults to `http://127.0.0.1:8000`. |
| `WORKFLOWIQ_ANALYTICS_TOKEN` | `frontend/.env.local` or frontend server env | Bearer token sent to FastAPI by the Next.js proxy. Must match the backend token. Do not prefix with `NEXT_PUBLIC_`. |

`WORKFLOWIQ_REPORT_ROOT`, `WORKFLOWIQ_REPORT_RUNS` and
`WORKFLOWIQ_ANALYTICS_TOKEN` are required on the FastAPI process, as described
in [`docs/API.md`](../docs/API.md#internal-report-backed-analytics-phases-1-and-2).

## Scripts

Run from `frontend/`:

```bash
npm run dev        # start the development server
npm run build      # production build
npm run start      # serve the production build
npm run typecheck  # TypeScript checks
npm run lint       # ESLint
npm run check      # typecheck + lint
```

## Dashboard access

Development binds to `127.0.0.1`. For a production session, set
`WORKFLOWIQ_DASHBOARD_USER` and `WORKFLOWIQ_DASHBOARD_PASSWORD` on the
Next.js server. Use a password of at least 16 characters, separate from the
analytics token. The browser prompts for these credentials before serving pages
or analytics requests. Use a TLS reverse proxy for remote access. This shared
operator account is suitable for the internal demo. Use organization-managed
identity if individual accounts and audit trails are required.

## Security model

The browser never receives the analytics bearer token. Client components call
same-origin `/api/analytics/*` routes, and the route handler at
`src/app/api/analytics/[...path]/route.ts`:

- accepts GET requests only
- only forwards paths under `process-mining/runs/...` with validated path segments
- adds `Authorization: Bearer <WORKFLOWIQ_ANALYTICS_TOKEN>` server-side
- returns `no-store` responses and does not forward arbitrary upstream headers
- preserves the backend's safe SVG headers (`Content-Type`,
  `Content-Security-Policy`, `x-content-type-options`, `Content-Disposition`)
  for visualization responses

Visualizations are fetched as blobs and displayed with `<img src={blobUrl}>`
rather than injected as inline SVG/XML. The app never requests case-level
records, `resource_workload.csv`, `case_conformance.csv` or
`handoff_durations.csv`, and the proxy rejects paths outside the allowlisted
process-mining prefix. Small cohorts below the API threshold are omitted or
suppressed by the backend; the UI labels null values and units explicitly.

The shared analytics token is for internal read-only aggregate access only. It
is not individual identity, role-based authorization or TLS termination for
external deployment.

## Routes

| Route | View |
|---|---|
| `/` | Approved run picker and setup guidance |
| `/runs/[runId]` | Run overview |
| `/runs/[runId]/process` | Process maps, variants, activities, transitions, lifecycle |
| `/runs/[runId]/bottlenecks` | Bottleneck candidates |
| `/runs/[runId]/rework` | Application and work-schedule repeats |
| `/runs/[runId]/impact` | Decision-bounded cohorts and outcome strata |
| `/runs/[runId]/conformance` | Chronological holdout, model details and deviations |
| `/runs/[runId]/resources` | Activity resource summary and resource changes |
| `/runs/[runId]/metadata` | Run metadata and exposed API surface |
| `/loans` | Planned loan case explorer |
| `/predictions` | Enter an observed prefix and review predictions and held-out baseline comparisons |
| `/simulations` | Planned simulation and optimization |

## Structure

```text
src/
  app/                         App Router pages, layout, proxy route, icon
  components/
    app-shell.tsx              Sidebar, run switcher and responsive navigation
    analytics/visual-viewer.tsx
    charts/ranked-bars.tsx
    landing/runs-home.tsx
    ui/                        Cards, tables, badges, states, pagination, tabs
    planned-feature.tsx
  features/analytics/          Implemented report-backed views
  features/loans/              Loan operations UI notes/roadmap
  lib/                         Types, formatting, API client, hooks, nav metadata
```

## Interface components

The shadcn registry config is in `components.json`. Navigation and tabs use
Radix primitives with local Tailwind styling. Recharts draws aggregate charts
from the same API responses as the existing tables. Inter Variable and
JetBrains Mono Variable are bundled locally through Fontsource.

## Metric scopes and limitations

The dashboard keeps the API's metric scopes distinct:

- **Retrospective full log**: discovery, transitions, bottlenecks, rework,
  resource summaries and handoffs. Includes events after the decision endpoint;
  not a prediction or causal claim.
- **Decision-bounded cohorts**: impact cohorts and outcome strata. Observational
  associations only; small TAT/cancellation statistics are suppressed.
- **Chronological holdout**: application-state model conformance evaluated on
  completed test cases starting at or after the cutoff. Fitness and precision
  are process-model metrics, not predictive accuracy or compliance findings.

All views are internal aggregate reporting and do not establish working hours,
utilization, headcount, service duration, guaranteed savings or lending
decisions.
