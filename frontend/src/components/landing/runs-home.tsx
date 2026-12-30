"use client";

import Link from "next/link";
import {
  ArrowRight,
  Database,
  FileCheck2,
  GitBranch,
  Repeat2,
  Route,
  Server,
  Timer,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import {
  EmptyPanel,
  ErrorPanel,
  LoadingPanel,
} from "@/components/ui/states";
import { useAnalytics } from "@/lib/hooks";
import type { RunList } from "@/lib/types";

const capabilityCards = [
  {
    label: "Process discovery",
    description:
      "Variants, activity frequencies, transitions, lifecycle counts and static directly-follows maps.",
    icon: Route,
    tone: "bg-indigo-50 text-indigo-600",
  },
  {
    label: "Bottleneck candidates",
    description:
      "Recorded elapsed gaps ranked by median and p90, with explicit non-additivity caveats.",
    icon: Timer,
    tone: "bg-amber-50 text-amber-600",
  },
  {
    label: "Rework diagnostics",
    description:
      "Repeated application activities and work-schedule rows, both clearly framed as investigation candidates.",
    icon: Repeat2,
    tone: "bg-rose-50 text-rose-600",
  },
  {
    label: "Impact cohorts",
    description:
      "Decision-bounded cohort TAT and outcome strata with small-cohort suppression.",
    icon: GitBranch,
    tone: "bg-sky-50 text-sky-600",
  },
  {
    label: "Conformance",
    description:
      "Chronological holdout replay metrics, application-state model visuals and deviation patterns.",
    icon: FileCheck2,
    tone: "bg-emerald-50 text-emerald-600",
  },
  {
    label: "Recorded resources",
    description:
      "Activity-level counts and adjacent resource-change rates without exposing individual resource IDs.",
    icon: Database,
    tone: "bg-violet-50 text-violet-600",
  },
] as const;

function CodeBlock({ title, code }: { title: string; code: string }) {
  return (
    <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
      <div className="flex items-center gap-2 border-b border-slate-800 px-4 py-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
        <Server className="h-3.5 w-3.5" aria-hidden="true" />
        {title}
      </div>
      <pre className="scrollbar-thin overflow-x-auto p-4 font-mono text-xs leading-6 text-slate-200">
        {code}
      </pre>
    </div>
  );
}

function ConfigurationGuide() {
  return (
    <SectionCard
      title="Connect the analytics service"
      description="Analytics is disabled by default. Configure the same analytics token on FastAPI and the Next.js server."
    >
      <div className="grid gap-4 lg:grid-cols-2">
        <CodeBlock
          title="FastAPI process"
          code={`export WORKFLOWIQ_REPORT_ROOT=artifacts/reports
export WORKFLOWIQ_REPORT_RUNS=process_mining-run-004
export WORKFLOWIQ_ANALYTICS_TOKEN=<32+ char secret>
python -m uvicorn backend.app.main:app --reload`}
        />
        <CodeBlock
          title="frontend/.env.local"
          code={`WORKFLOWIQ_API_URL=http://127.0.0.1:8000
WORKFLOWIQ_ANALYTICS_TOKEN=<same secret>

# then from frontend/
npm run dev`}
        />
      </div>
      <div className="mt-4 space-y-2 text-xs leading-6 text-slate-500">
        <p>
          Use an approved report run ID from{" "}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-slate-700">
            artifacts/reports/
          </code>{" "}
          (contract version 1.0) and a token with at least 32 non-whitespace
          characters. Restart both processes after changing environment
          variables.
        </p>
        <p>
          The browser calls same-origin{" "}
          <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-slate-700">
            /api/analytics/*
          </code>{" "}
          routes. The Next.js server adds the bearer token and forwards only
          allowlisted GET requests to the process-mining API.
        </p>
      </div>
    </SectionCard>
  );
}

export function RunsHome() {
  const runs = useAnalytics<RunList>("/process-mining/runs");

  return (
    <>
      <section aria-labelledby="approved-runs">
        <div id="approved-runs">
          <PageHeader
            eyebrow="Loan operations"
            title="Report runs"
            description="Choose a report to review loan workflows, delays, rework, and process conformance."
            badges={runs.data && <Badge tone="emerald">{runs.data.run_ids.length} approved</Badge>}
          />
        </div>

        {runs.error && (
          <div className="space-y-5">
            <ErrorPanel
              error={runs.error}
              onRetry={runs.reload}
              title={
                runs.error.status === 401
                  ? "Analytics token mismatch"
                  : "Analytics connection unavailable"
              }
            />
            <ConfigurationGuide />
          </div>
        )}

        {!runs.error && runs.isLoading && <LoadingPanel rows={3} />}

        {!runs.error && runs.data && runs.data.run_ids.length === 0 && (
          <div className="space-y-5">
            <div className="rounded-2xl border border-slate-200 bg-white">
              <EmptyPanel
                title="No approved runs configured"
                description="The analytics API is reachable, but WORKFLOWIQ_REPORT_RUNS does not list any run IDs."
              />
            </div>
            <ConfigurationGuide />
          </div>
        )}

        {!runs.error && runs.data && runs.data.run_ids.length > 0 && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {runs.data.run_ids.map((runId) => (
              <Link
                key={runId}
                href={`/runs/${encodeURIComponent(runId)}`}
                className="group flex flex-col rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-lg hover:shadow-indigo-950/5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                    <Route className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <Badge tone="emerald">Approved run</Badge>
                </div>
                <h3 className="mt-4 break-all font-mono text-sm font-semibold text-slate-900">
                  {runId}
                </h3>
                <p className="mt-1.5 flex-1 text-xs leading-5 text-slate-500">
                  View the run summary and supporting analytics.
                </p>
                <span className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 group-hover:text-indigo-500">
                  Open overview
                  <ArrowRight
                    className="h-3.5 w-3.5 transition group-hover:translate-x-0.5"
                    aria-hidden="true"
                  />
                </span>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="mt-9" aria-labelledby="available-heading">
        <div className="mb-3">
          <h2
            id="available-heading"
            className="text-base font-semibold tracking-tight text-slate-900"
          >
            Available analysis
          </h2>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {capabilityCards.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.label}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]"
              >
                <span
                  className={`flex h-9 w-9 items-center justify-center rounded-lg ${item.tone}`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
                <h3 className="mt-3.5 text-sm font-semibold text-slate-900">
                  {item.label}
                </h3>
                <p className="mt-1 text-xs leading-5 text-slate-500">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

    </>
  );
}
