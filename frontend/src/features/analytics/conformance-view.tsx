"use client";

import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  FileCheck2,
  Layers,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

import { VisualViewer } from "@/components/analytics/visual-viewer";
import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import {
  DefinitionList,
  InfoNote,
  ScopeBanner,
} from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import {
  EmptyPanel,
  ErrorPanel,
  LoadingPanel,
  TableLoading,
} from "@/components/ui/states";
import { StatCard } from "@/components/ui/stat-card";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  formatDateTimeUtc,
  formatDecimal,
  formatNumber,
  formatPercent,
} from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import { modelVisualIds } from "@/lib/nav";
import type {
  AggregatePage,
  AnalyticsSummary,
  ConformanceOutcomeRow,
  DeviationRow,
} from "@/lib/types";

function OutcomesTable({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(10);
  const query = useAnalytics<AggregatePage<ConformanceOutcomeRow>>(
    withQuery(runPath(runId, "/conformance"), { offset, limit }),
  );

  return (
    <SectionCard
      title="Conformance by terminal outcome"
      description="Held-out fitting rate and average trace fitness grouped by the terminal activity observed in the test period."
      contentClassName="p-0"
    >
      {query.error && (
        <div className="p-5">
          <ErrorPanel error={query.error} onRetry={query.reload} />
        </div>
      )}
      {!query.error && !query.data && <TableLoading rows={4} cols={5} />}
      {query.data && query.data.items.length === 0 && (
        <EmptyPanel
          title="No outcome aggregates"
          description="No terminal outcome groups meet the minimum case-support threshold."
        />
      )}
      {query.data && query.data.items.length > 0 && (
        <>
          <Table minWidthClassName="min-w-[680px]">
            <THead>
              <tr>
                <Th>Terminal activity</Th>
                <Th align="right">Total cases</Th>
                <Th align="right">Fitting cases</Th>
                <Th align="right">Avg fitness</Th>
                <Th align="right">Fitting rate</Th>
              </tr>
            </THead>
            <TBody>
              {query.data.items.map((row) => (
                <tr key={row.terminal_activity} className="hover:bg-slate-50/70">
                  <Td className="font-medium text-slate-900">
                    {row.terminal_activity}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.total_cases)}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.fitting_cases)}
                  </Td>
                  <Td align="right" numeric>
                    {formatDecimal(row.average_fitness, 4)}
                  </Td>
                  <Td align="right" numeric>
                    <span className="inline-flex items-center justify-end gap-2">
                      <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:inline-block">
                        <span
                          className="block h-full rounded-full bg-emerald-500"
                          style={{
                            width: `${Math.min(100, row.fitting_rate_pct)}%`,
                          }}
                        />
                      </span>
                      <span className="font-semibold text-slate-900">
                        {formatPercent(row.fitting_rate_pct, 2)}
                      </span>
                    </span>
                  </Td>
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            offset={offset}
            limit={limit}
            total={query.data.total}
            onOffsetChange={setOffset}
            onLimitChange={(next) => {
              setLimit(next);
              setOffset(0);
            }}
          />
        </>
      )}
    </SectionCard>
  );
}

function DeviationsTable({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(10);
  const query = useAnalytics<AggregatePage<DeviationRow>>(
    withQuery(runPath(runId, "/deviations"), { offset, limit }),
  );

  return (
    <SectionCard
      title="Held-out deviation patterns"
      description="Observed trace patterns from the chronological holdout that did not fit the mined application-state model. Only patterns supported by at least 10 distinct cases are exposed."
      contentClassName="p-0"
    >
      {query.error && (
        <div className="p-5">
          <ErrorPanel error={query.error} onRetry={query.reload} />
        </div>
      )}
      {!query.error && !query.data && <TableLoading rows={4} cols={6} />}
      {query.data && query.data.items.length === 0 && (
        <EmptyPanel
          title="No supported deviation patterns"
          description="No non-fitting pattern met the minimum distinct-case support threshold, or all held-out traces fit the model."
        />
      )}
      {query.data && query.data.items.length > 0 && (
        <>
          <Table minWidthClassName="min-w-[920px]">
            <THead>
              <tr>
                <Th>Terminal activity</Th>
                <Th>Variant</Th>
                <Th align="right">Cases</Th>
                <Th align="right">Mean fitness</Th>
                <Th align="right">Missing tokens</Th>
                <Th align="right">Remaining tokens</Th>
              </tr>
            </THead>
            <TBody>
              {query.data.items.map((row, index) => (
                <tr
                  key={`${row.terminal_activity}-${row.variant}-${index}`}
                  className="hover:bg-slate-50/70"
                >
                  <Td className="font-medium text-slate-900">
                    {row.terminal_activity}
                  </Td>
                  <Td className="min-w-[240px] max-w-[520px]">
                    <span className="break-words font-mono text-xs leading-5 text-slate-600">
                      {row.variant}
                    </span>
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.case_count)}
                  </Td>
                  <Td align="right" numeric>
                    {formatDecimal(row.mean_fitness, 4)}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.missing_tokens)}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.remaining_tokens)}
                  </Td>
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            offset={offset}
            limit={limit}
            total={query.data.total}
            onOffsetChange={setOffset}
            onLimitChange={(next) => {
              setLimit(next);
              setOffset(0);
            }}
          />
        </>
      )}
    </SectionCard>
  );
}

export function ConformanceView() {
  const runId = useRunId();
  const summary = useAnalytics<AnalyticsSummary>(
    runId ? runPath(runId, "/summary") : null,
  );

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Application-state model"
        title="Conformance & model diagnostics"
        description="Evaluate the Inductive Miner model on completed application-state traces that start at or after the chronological cutoff."
        badges={<Badge tone="emerald">Chronological holdout</Badge>}
      />
      <ScopeBanner scope="chronological_test" />

      {summary.error && (
        <ErrorPanel
          error={summary.error}
          onRetry={summary.reload}
          title="Could not load conformance summary"
        />
      )}
      {!summary.error && !summary.data && <LoadingPanel rows={8} />}

      {summary.data && (
        <div className="space-y-6">
          <section aria-labelledby="split-heading">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2
                id="split-heading"
                className="text-base font-semibold tracking-tight text-slate-900"
              >
                Chronological split
              </h2>
              <Badge tone="emerald">
                Cutoff {formatDateTimeUtc(summary.data.model.cutoff_utc)} UTC
              </Badge>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard
                label="Eligible completed cases"
                value={formatNumber(summary.data.model.eligible_completed_cases)}
                hint={`${formatNumber(summary.data.model.excluded_open_cases)} open cases excluded from conformance`}
                icon={<Layers className="h-4 w-4" aria-hidden="true" />}
                tone="slate"
              />
              <StatCard
                label="Training cases"
                value={formatNumber(summary.data.model.training_cases)}
                hint={`${formatNumber(summary.data.model.training_events)} application-state training events`}
                icon={<FileCheck2 className="h-4 w-4" aria-hidden="true" />}
                tone="indigo"
              />
              <StatCard
                label="Held-out test cases"
                value={formatNumber(summary.data.model.test_cases)}
                hint="Completed cases starting at or after the cutoff"
                icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
                tone="emerald"
              />
              <StatCard
                label="Excluded crossing cases"
                value={formatNumber(summary.data.model.excluded_crossing_cases)}
                hint="Cases that start before and end after the cutoff are excluded"
                icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
                tone="amber"
              />
            </div>
          </section>

          <section aria-labelledby="replay-heading">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2
                id="replay-heading"
                className="text-base font-semibold tracking-tight text-slate-900"
              >
                Held-out token-replay metrics
              </h2>
              <span className="text-xs text-slate-500">
                Evaluated on {formatNumber(summary.data.conformance.evaluated_cases)} cases
              </span>
            </div>
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              <StatCard
                label="Fitting case rate"
                value={formatPercent(summary.data.conformance.fitting_cases_pct, 2)}
                hint={`${formatNumber(summary.data.conformance.fitting_cases)} fitting · ${formatNumber(summary.data.conformance.non_fitting_cases)} non-fitting`}
                icon={<CheckCircle2 className="h-4 w-4" aria-hidden="true" />}
                tone="emerald"
              />
              <StatCard
                label="Average trace fitness"
                value={formatDecimal(summary.data.conformance.average_trace_fitness, 5)}
                unit="fraction"
                hint="Mean token-replay fitness across held-out cases"
                icon={<TrendingUp className="h-4 w-4" aria-hidden="true" />}
                tone="sky"
              />
              <StatCard
                label="Log fitness"
                value={formatDecimal(summary.data.conformance.log_fitness, 5)}
                unit="fraction"
                hint="Aggregate fitness on the held-out event log"
                icon={<TrendingUp className="h-4 w-4" aria-hidden="true" />}
                tone="indigo"
              />
              <StatCard
                label="Precision"
                value={formatDecimal(summary.data.conformance.precision, 5)}
                unit="fraction"
                hint="Process-model precision, not classifier precision"
                icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
                tone="indigo"
              />
              <StatCard
                label="Non-fitting cases"
                value={formatNumber(summary.data.conformance.non_fitting_cases)}
                hint={`${formatNumber(summary.data.conformance.total_missing_tokens)} missing · ${formatNumber(summary.data.conformance.total_remaining_tokens)} remaining replay tokens`}
                icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
                tone="amber"
              />
              <StatCard
                label="Cases without A_Complete"
                value={formatNumber(summary.data.conformance.cases_without_a_complete)}
                hint="Deviations from the mined historical model, not proven violations"
                icon={<AlertTriangle className="h-4 w-4" aria-hidden="true" />}
                tone="rose"
              />
            </div>
          </section>

          <SectionCard
            title="Model and split details"
            description="The structured model uses the application-state projection of pre-decision events. Exported diagrams represent the application-state model, not the entire lifecycle log."
          >
            <DefinitionList
              columns={4}
              items={[
                {
                  label: "Algorithm",
                  value: summary.data.model.algorithm,
                },
                {
                  label: "Activity projection",
                  value: summary.data.model.activity_projection,
                },
                {
                  label: "Noise threshold",
                  value: formatDecimal(summary.data.model.noise_threshold, 2),
                },
                {
                  label: "Evaluation split",
                  value: summary.data.conformance.evaluation_split,
                },
                {
                  label: "Cutoff (UTC)",
                  value: formatDateTimeUtc(summary.data.model.cutoff_utc),
                },
                {
                  label: "Training events",
                  value: formatNumber(summary.data.model.training_events),
                },
                {
                  label: "Petri net places / transitions / arcs",
                  value: `${formatNumber(summary.data.model.petri_net_places)} / ${formatNumber(summary.data.model.petri_net_transitions)} / ${formatNumber(summary.data.model.petri_net_arcs)}`,
                },
                {
                  label: "Visible / silent transitions",
                  value: `${formatNumber(summary.data.model.visible_transitions)} / ${formatNumber(summary.data.model.silent_transitions)}`,
                },
                {
                  label: "Consumed tokens",
                  value: formatNumber(summary.data.conformance.total_consumed_tokens),
                },
                {
                  label: "Produced tokens",
                  value: formatNumber(summary.data.conformance.total_produced_tokens),
                },
                {
                  label: "Missing tokens",
                  value: formatNumber(summary.data.conformance.total_missing_tokens),
                },
                {
                  label: "Remaining tokens",
                  value: formatNumber(summary.data.conformance.total_remaining_tokens),
                },
              ]}
            />
          </SectionCard>

          <SectionCard
            title="Application-state model visuals"
            description="Static, sanitized exports of the model learned from training-period application-state traces."
          >
            <VisualViewer runId={runId} visualIds={modelVisualIds} />
          </SectionCard>

          <OutcomesTable runId={runId} />
          <DeviationsTable runId={runId} />

          <InfoNote tone="amber">
            <strong>Interpretation boundaries:</strong>{" "}
            {formatPercent(summary.data.conformance.fitting_cases_pct, 1)} is
            a fitting-case rate, not future prediction accuracy. Fitness measures
            how well traces replay on the mined model; precision measures model
            behavior, not classifier precision. High fitness does not establish
            regulatory compliance or predict a case outcome.
          </InfoNote>
        </div>
      )}
    </>
  );
}
