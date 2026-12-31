"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Clock,
  Database,
  FileCheck2,
  GitBranch,
  Layers,
  Repeat2,
  Route,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

import { RankedBars } from "@/components/charts/ranked-bars";
import { Badge } from "@/components/ui/badge";
import { buttonStyles } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { ScopeBanner } from "@/components/ui/misc";
import { StatCard } from "@/components/ui/stat-card";
import {
  EmptyPanel,
  ErrorPanel,
  InlineError,
  LoadingPanel,
} from "@/components/ui/states";
import { SectionCard } from "@/components/ui/card";
import {
  formatDateTimeUtc,
  formatDecimal,
  formatHours,
  formatNumber,
  formatPercent,
} from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import type {
  AnalyticsSummary,
  AggregatePage,
  BottleneckRow,
  ConformanceOutcomeRow,
} from "@/lib/types";

const moduleLinks = [
  {
    href: "process",
    label: "Process maps & variants",
    description: "Explore activity counts, variants, transitions and DFG maps.",
    icon: Route,
    tone: "bg-indigo-50 text-indigo-600",
  },
  {
    href: "bottlenecks",
    label: "Bottleneck candidates",
    description: "Inspect recorded elapsed gaps ranked by median and p90.",
    icon: Clock,
    tone: "bg-amber-50 text-amber-600",
  },
  {
    href: "rework",
    label: "Rework diagnostics",
    description: "Review repeated application and work-schedule activities.",
    icon: Repeat2,
    tone: "bg-rose-50 text-rose-600",
  },
  {
    href: "impact",
    label: "Impact cohorts",
    description: "Compare retrospective TAT across decision-bounded cohorts.",
    icon: GitBranch,
    tone: "bg-sky-50 text-sky-600",
  },
  {
    href: "conformance",
    label: "Conformance",
    description: "Inspect the chronological holdout and model deviations.",
    icon: FileCheck2,
    tone: "bg-emerald-50 text-emerald-600",
  },
  {
    href: "resources",
    label: "Recorded resources",
    description: "View activity-level resource counts and adjacent handoffs.",
    icon: Database,
    tone: "bg-violet-50 text-violet-600",
  },
] as const;

export function OverviewView() {
  const runId = useRunId();
  const summary = useAnalytics<AnalyticsSummary>(
    runId ? runPath(runId, "/summary") : null,
  );
  const outcomes = useAnalytics<AggregatePage<ConformanceOutcomeRow>>(
    runId
      ? withQuery(runPath(runId, "/conformance"), { offset: 0, limit: 100 })
      : null,
  );
  const bottlenecks = useAnalytics<AggregatePage<BottleneckRow>>(
    runId
      ? withQuery(runPath(runId, "/bottlenecks"), { offset: 0, limit: 5 })
      : null,
  );

  return (
    <>
      <PageHeader
        eyebrow="Approved report run"
        title="Run overview"
        description="Case volumes, observed workflow patterns, and held-out model conformance."
        badges={
          <>
            <Badge tone="slate" className="font-mono text-[10px]">
              {runId}
            </Badge>
            {summary.data && (
              <Badge tone="indigo">
                Contract v{summary.data.report_contract_version}
              </Badge>
            )}
          </>
        }
        actions={
          runId ? (
            <>
              <Link
                href={`/runs/${encodeURIComponent(runId)}/conformance`}
                className={buttonStyles({ variant: "secondary", size: "sm" })}
              >
                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                Conformance
              </Link>
              <Link
                href={`/runs/${encodeURIComponent(runId)}/process`}
                className={buttonStyles({ variant: "primary", size: "sm" })}
              >
                Explore process
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </>
          ) : undefined
        }
      />

      {summary.error && (
        <ErrorPanel
          error={summary.error}
          onRetry={summary.reload}
          title="Could not load the run summary"
        />
      )}

      {!summary.error && !summary.data && <LoadingPanel rows={7} />}

      {summary.data && (
        <div className="space-y-6">
          <section aria-labelledby="discovery-heading">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2
                  id="discovery-heading"
                  className="text-base font-semibold tracking-tight text-slate-900"
                >
                  Event log discovery
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  Retrospective full-log aggregates · generated{" "}
                  {formatDateTimeUtc(summary.data.generated_at_utc)} UTC
                </p>
              </div>
              <Badge tone="indigo">Retrospective full log</Badge>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Total cases"
                value={formatNumber(summary.data.discovery.total_cases)}
                hint={`${formatNumber(summary.data.discovery.unique_activities)} recorded activities · ${formatNumber(summary.data.discovery.unique_lifecycle_transitions)} lifecycle transitions`}
                icon={<Layers className="h-4 w-4" aria-hidden="true" />}
                tone="indigo"
              />
              <StatCard
                label="Accepted events"
                value={formatNumber(summary.data.discovery.total_events)}
                hint={`${formatNumber(summary.data.discovery.total_transitions)} total adjacent transitions`}
                icon={<Activity className="h-4 w-4" aria-hidden="true" />}
                tone="sky"
              />
              <StatCard
                label="Observed variants"
                value={formatNumber(summary.data.discovery.unique_variants)}
                hint={`${formatNumber(summary.data.discovery.unique_transitions)} unique directly-follows transitions`}
                icon={<Route className="h-4 w-4" aria-hidden="true" />}
                tone="emerald"
              />
              <StatCard
                label="Mean events per case"
                value={formatDecimal(summary.data.discovery.average_events_per_case, 2)}
                hint="Full-log average including post-decision work"
                icon={<BarChart3 className="h-4 w-4" aria-hidden="true" />}
                tone="amber"
              />
            </div>
          </section>

          <section aria-labelledby="conformance-heading">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2
                  id="conformance-heading"
                  className="text-base font-semibold tracking-tight text-slate-900"
                >
                  Held-out application-state conformance
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  {summary.data.model.algorithm} · {summary.data.model.activity_projection}{" "}
                  projection · cutoff {formatDateTimeUtc(summary.data.model.cutoff_utc)} UTC
                </p>
              </div>
              <Badge tone="emerald">Chronological holdout</Badge>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Fitting case rate"
                value={formatPercent(summary.data.conformance.fitting_cases_pct, 2)}
                hint={`${formatNumber(summary.data.conformance.fitting_cases)} of ${formatNumber(summary.data.conformance.evaluated_cases)} held-out cases fit the model`}
                icon={<FileCheck2 className="h-4 w-4" aria-hidden="true" />}
                tone="emerald"
              />
              <StatCard
                label="Average trace fitness"
                value={formatDecimal(summary.data.conformance.average_trace_fitness, 4)}
                unit="fraction"
                hint={`Log fitness ${formatDecimal(summary.data.conformance.log_fitness, 4)} · high fitness is not predictive accuracy`}
                icon={<TrendingUp className="h-4 w-4" aria-hidden="true" />}
                tone="sky"
              />
              <StatCard
                label="Process-model precision"
                value={formatDecimal(summary.data.conformance.precision, 4)}
                unit="fraction"
                hint="Model precision, not classifier precision"
                icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
                tone="indigo"
              />
              <StatCard
                label="Held-out test cases"
                value={formatNumber(summary.data.model.test_cases)}
                hint={`${formatNumber(summary.data.model.training_cases)} training · ${formatNumber(summary.data.model.excluded_crossing_cases)} crossing excluded`}
                icon={<Layers className="h-4 w-4" aria-hidden="true" />}
                tone="slate"
              />
            </div>
          </section>

          <div className="grid gap-5 xl:grid-cols-2">
            <SectionCard
              title="Conformance by terminal outcome"
              description="Held-out fitting rate and average fitness stratified by terminal activity."
              actions={
                <Badge tone="emerald">Chronological holdout</Badge>
              }
            >
              {outcomes.error && (
                <InlineError error={outcomes.error} onRetry={outcomes.reload} />
              )}
              {!outcomes.error && !outcomes.data && (
                <div className="space-y-3">
                  {Array.from({ length: 3 }).map((_, index) => (
                    <div
                      key={index}
                      className="h-10 animate-pulse rounded-lg bg-slate-100"
                    />
                  ))}
                </div>
              )}
              {outcomes.data && (
                <RankedBars
                  color="emerald"
                  unit="%"
                  items={outcomes.data.items.slice(0, 8).map((row) => ({
                    label: row.terminal_activity,
                    value: row.fitting_rate_pct,
                    displayValue: formatPercent(row.fitting_rate_pct, 1),
                    sublabel: `${formatNumber(row.fitting_cases)} of ${formatNumber(row.total_cases)} cases fit · avg fitness ${formatDecimal(row.average_fitness, 4)}`,
                  }))}
                  maxValue={100}
                  emptyLabel="No outcome cohorts meet the disclosure threshold."
                />
              )}
            </SectionCard>

            <SectionCard
              title="Top bottleneck candidates"
              description="Transition candidates ranked by observed median elapsed gap. Overlapping gaps are not additive waiting time."
              actions={
                <Link
                  href={
                    runId
                      ? `/runs/${encodeURIComponent(runId)}/bottlenecks`
                      : "#"
                  }
                  className={buttonStyles({ variant: "ghost", size: "sm" })}
                >
                  View all
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              }
            >
              {bottlenecks.error && (
                <InlineError
                  error={bottlenecks.error}
                  onRetry={bottlenecks.reload}
                />
              )}
              {!bottlenecks.error && !bottlenecks.data && (
                <div className="space-y-3">
                  {Array.from({ length: 5 }).map((_, index) => (
                    <div
                      key={index}
                      className="h-9 animate-pulse rounded-lg bg-slate-100"
                    />
                  ))}
                </div>
              )}
              {bottlenecks.data &&
                (bottlenecks.data.items.length === 0 ? (
                  <EmptyPanel
                    title="No bottleneck candidates"
                    description="No transition pairs met the minimum case-support threshold."
                  />
                ) : (
                  <RankedBars
                    color="amber"
                    unit="h"
                    items={bottlenecks.data.items.map((row) => ({
                      label: `${row.activity} → ${row.next_activity}`,
                      value: row.median_hours,
                      displayValue: `${formatHours(row.median_hours, 1)} median`,
                      sublabel: `${formatNumber(row.frequency)} transitions · ${formatNumber(row.case_count)} cases · p90 ${formatHours(row.p90_hours, 1)}`,
                    }))}
                  />
                ))}
              {bottlenecks.data && bottlenecks.data.items.length > 0 && (
                <p className="mt-4 text-[11px] leading-5 text-slate-400">
                  Minimum case support: {bottlenecks.data.minimum_case_support}.
                  Hours are recorded elapsed gaps, not service time or labor cost.
                </p>
              )}
            </SectionCard>
          </div>

          <SectionCard
            title="Explore this report"
            description="Each view states its metric scope, units and known limitations."
          >
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {moduleLinks.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={
                      runId
                        ? `/runs/${encodeURIComponent(runId)}/${item.href}`
                        : "#"
                    }
                    className="group flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 transition hover:border-indigo-200 hover:bg-indigo-50/30 hover:shadow-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600"
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${item.tone}`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900">
                          {item.label}
                        </span>
                        <ArrowRight
                          className="h-3.5 w-3.5 shrink-0 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-indigo-500"
                          aria-hidden="true"
                        />
                      </span>
                      <span className="mt-1 block text-xs leading-5 text-slate-500">
                        {item.description}
                      </span>
                    </span>
                  </Link>
                );
              })}
            </div>
          </SectionCard>

          <details className="rounded-xl border border-slate-200 bg-white p-4">
            <summary className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-800">
              <span aria-hidden="true">＋</span> How to read these metrics
            </summary>
            <div className="mt-3 grid gap-3 lg:grid-cols-3">
              {(
                [
                  "retrospective_full_log",
                  "decision_bounded_cohorts",
                  "chronological_test",
                ] as const
              ).map((scope) => (
                <div key={scope} className="min-w-0">
                  <ScopeBanner scope={scope} className="mb-0 h-full" />
                </div>
              ))}
            </div>
          </details>

          <div className="rounded-2xl border border-slate-200 bg-white px-5 py-4 text-xs leading-6 text-slate-500 sm:px-6">
            <p>
              <span className="font-semibold text-slate-700">Provenance:</span>{" "}
              run <code className="font-mono text-slate-700">{summary.data.run_id}</code>,
              report contract{" "}
              <code className="font-mono text-slate-700">
                {summary.data.report_contract_version}
              </code>
              , generated{" "}
              <code className="font-mono text-slate-700">
                {formatDateTimeUtc(summary.data.generated_at_utc)} UTC
              </code>
              . Small cohorts below {formatNumber(10)} cases are omitted or
              suppressed by the API. These are internal aggregate reports, not
              an anonymization guarantee.
            </p>
          </div>
        </div>
      )}
    </>
  );
}
