"use client";

import { useState } from "react";
import { Filter } from "lucide-react";

import { RankedBars } from "@/components/charts/ranked-bars";
import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import {
  FeaturePill,
  InfoNote,
  NullValue,
  ScopeBanner,
} from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import {
  EmptyPanel,
  ErrorPanel,
  TableLoading,
} from "@/components/ui/states";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  formatDays,
  formatHours,
  formatNumber,
  formatPercent,
} from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import type {
  AggregatePage,
  ImpactRow,
  OutcomeImpactRow,
} from "@/lib/types";

const TAT_SUPPRESSION_TITLE =
  "Unavailable because fewer than 10 TAT observations exist for this cohort.";
const CANCELLATION_SUPPRESSION_TITLE =
  "Unavailable because fewer than 10 completed cases exist for this cohort.";

function OutcomeStatusBadge({ status }: { status: string }) {
  const normalized = status.toLowerCase();
  if (normalized.includes("pending")) return <Badge tone="emerald">{status}</Badge>;
  if (normalized.includes("denied")) return <Badge tone="rose">{status}</Badge>;
  if (normalized.includes("cancel")) return <Badge tone="amber">{status}</Badge>;
  return <Badge tone="neutral">{status}</Badge>;
}

export function ImpactView() {
  const runId = useRunId();
  const [feature, setFeature] = useState("");
  const [cohortOffset, setCohortOffset] = useState(0);
  const [cohortLimit, setCohortLimit] = useState(10);
  const [outcomeOffset, setOutcomeOffset] = useState(0);
  const [outcomeLimit, setOutcomeLimit] = useState(10);

  const featureParam = feature || undefined;

  const cohortOptions = useAnalytics<AggregatePage<ImpactRow>>(
    runId
      ? withQuery(runPath(runId, "/impact"), { offset: 0, limit: 100 })
      : null,
  );
  const outcomeOptions = useAnalytics<AggregatePage<OutcomeImpactRow>>(
    runId
      ? withQuery(runPath(runId, "/impact/by-outcome"), { offset: 0, limit: 100 })
      : null,
  );

  const chart = useAnalytics<AggregatePage<ImpactRow>>(
    runId
      ? withQuery(runPath(runId, "/impact"), {
          offset: 0,
          limit: 8,
          feature: featureParam,
        })
      : null,
  );
  const cohortTable = useAnalytics<AggregatePage<ImpactRow>>(
    runId
      ? withQuery(runPath(runId, "/impact"), {
          offset: cohortOffset,
          limit: cohortLimit,
          feature: featureParam,
        })
      : null,
  );
  const outcomeTable = useAnalytics<AggregatePage<OutcomeImpactRow>>(
    runId
      ? withQuery(runPath(runId, "/impact/by-outcome"), {
          offset: outcomeOffset,
          limit: outcomeLimit,
          feature: featureParam,
        })
      : null,
  );

  if (!runId) return null;

  const featureSet = new Set<string>();
  for (const row of cohortOptions.data?.items ?? []) featureSet.add(row.feature);
  for (const row of outcomeOptions.data?.items ?? []) featureSet.add(row.feature);
  if (feature) featureSet.add(feature);
  const features = Array.from(featureSet).sort();

  function handleFeatureChange(next: string) {
    setFeature(next);
    setCohortOffset(0);
    setOutcomeOffset(0);
  }

  const chartItems = (chart.data?.items ?? [])
    .filter((row) => row.median_tat_days !== null)
    .map((row) => ({
      label: `${row.feature} = ${row.cohort}`,
      value: row.median_tat_days as number,
      displayValue: formatDays(row.median_tat_days, 2),
      sublabel: `${formatNumber(row.tat_observations)} TAT observations · ${formatNumber(row.completed_cases)} of ${formatNumber(row.total_cases)} completed`,
    }));

  return (
    <>
      <PageHeader
        eyebrow="Investigation"
        title="Decision-bounded impact cohorts"
        description="Compare retrospective turnaround time and case outcomes across cohorts defined at the decision endpoint."
        badges={<Badge tone="sky">Decision-bounded cohorts</Badge>}
      />
      <ScopeBanner scope="decision_bounded_cohorts" />

      <div className="space-y-6">
        <SectionCard
          title="Feature filter"
          description="Select an exact feature to restrict both cohort and outcome-strata tables. Options come from the first 100 supported entries."
          contentClassName="p-4 sm:px-5"
        >
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <label
              htmlFor="impact-feature"
              className="flex items-center gap-2 text-xs font-medium text-slate-600"
            >
              <Filter className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              Feature
            </label>
            <select
              id="impact-feature"
              value={feature}
              onChange={(event) => handleFeatureChange(event.target.value)}
              className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium text-slate-700 shadow-sm focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100 sm:max-w-sm"
            >
              <option value="">All features</option>
              {features.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          {feature && (
            <p className="mt-3 text-xs text-slate-500">
              Showing cohorts for{" "}
              <span className="font-mono text-slate-700">{feature}</span>.
            </p>
          )}
        </SectionCard>

        <SectionCard
          title="Median TAT by cohort"
          description="Cohort turnaround time in days. Null statistics are omitted from the chart and shown as suppressed in the table."
        >
          {chart.error && (
            <ErrorPanel error={chart.error} onRetry={chart.reload} />
          )}
          {!chart.error && !chart.data && (
            <div className="space-y-4">
              {Array.from({ length: 4 }).map((_, index) => (
                <div
                  key={index}
                  className="h-11 animate-pulse rounded-lg bg-slate-100"
                />
              ))}
            </div>
          )}
          {chart.data && (
            <RankedBars
              color="sky"
              unit="d"
              items={chartItems}
              emptyLabel="No median TAT values are available for the visible cohorts. Statistics require at least 10 TAT observations."
            />
          )}
          {chart.data && chartItems.length > 0 && (
            <p className="mt-4 text-[11px] leading-5 text-slate-400">
              Shown cohorts: {formatNumber(chartItems.length)} of{" "}
              {formatNumber(chart.data.items.length)} on the first chart page.
              Medians describe historical associations, not causal effects.
            </p>
          )}
        </SectionCard>

        <SectionCard
          title="Cohort outcome and TAT table"
          description="TAT values are in elapsed days. Mean, median and p90 are suppressed when fewer than 10 TAT observations exist; cancellation rate is suppressed when fewer than 10 cases are completed."
          contentClassName="p-0"
        >
          {cohortTable.error && (
            <div className="p-5">
              <ErrorPanel
                error={cohortTable.error}
                onRetry={cohortTable.reload}
              />
            </div>
          )}
          {!cohortTable.error && !cohortTable.data && (
            <TableLoading rows={6} cols={10} />
          )}
          {cohortTable.data && cohortTable.data.items.length === 0 && (
            <EmptyPanel
              title="No supported cohorts"
              description="No cohorts meet the minimum case-support threshold for this feature selection."
            />
          )}
          {cohortTable.data && cohortTable.data.items.length > 0 && (
            <>
              <Table minWidthClassName="min-w-[1420px]">
                <THead>
                  <tr>
                    <Th>Feature</Th>
                    <Th>Cohort</Th>
                    <Th align="right">Total cases</Th>
                    <Th align="right">Completed</Th>
                    <Th align="right">Open</Th>
                    <Th align="right">TAT obs</Th>
                    <Th align="right">Mean TAT (d)</Th>
                    <Th align="right">Median TAT (d)</Th>
                    <Th align="right">P90 TAT (d)</Th>
                    <Th align="right">Cancelled</Th>
                    <Th align="right">Denied</Th>
                    <Th align="right">Pending</Th>
                    <Th align="right">Cancellation rate</Th>
                  </tr>
                </THead>
                <TBody>
                  {cohortTable.data.items.map((row, index) => (
                    <tr
                      key={`${row.feature}-${row.cohort}-${index}`}
                      className="hover:bg-slate-50/70"
                    >
                      <Td>
                        <FeaturePill>{row.feature}</FeaturePill>
                      </Td>
                      <Td className="font-medium text-slate-900">
                        {row.cohort}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.total_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.completed_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.open_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.tat_observations)}
                      </Td>
                      <Td align="right" numeric>
                        {row.mean_tat_days === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatDays(row.mean_tat_days, 2)
                        )}
                      </Td>
                      <Td align="right" numeric className="font-semibold text-slate-900">
                        {row.median_tat_days === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatDays(row.median_tat_days, 2)
                        )}
                      </Td>
                      <Td align="right" numeric>
                        {row.p90_tat_days === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatDays(row.p90_tat_days, 2)
                        )}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.cancelled_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.denied_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.pending_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {row.cancellation_rate_pct === null ? (
                          <NullValue title={CANCELLATION_SUPPRESSION_TITLE} />
                        ) : (
                          formatPercent(row.cancellation_rate_pct, 2)
                        )}
                      </Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
              <Pagination
                offset={cohortOffset}
                limit={cohortLimit}
                total={cohortTable.data.total}
                limitOptions={[10, 25, 50, 100]}
                onOffsetChange={setCohortOffset}
                onLimitChange={(next) => {
                  setCohortLimit(next);
                  setCohortOffset(0);
                }}
              />
            </>
          )}
        </SectionCard>

        <SectionCard
          title="TAT stratified by case status"
          description="Elapsed hours by completed outcome stratum. Null entries indicate fewer than 10 observations in that stratum."
          contentClassName="p-0"
        >
          {outcomeTable.error && (
            <div className="p-5">
              <ErrorPanel
                error={outcomeTable.error}
                onRetry={outcomeTable.reload}
              />
            </div>
          )}
          {!outcomeTable.error && !outcomeTable.data && (
            <TableLoading rows={5} cols={8} />
          )}
          {outcomeTable.data && outcomeTable.data.items.length === 0 && (
            <EmptyPanel
              title="No outcome strata"
              description="No outcome strata meet the minimum case-support threshold for this feature selection."
            />
          )}
          {outcomeTable.data && outcomeTable.data.items.length > 0 && (
            <>
              <Table minWidthClassName="min-w-[960px]">
                <THead>
                  <tr>
                    <Th>Feature</Th>
                    <Th>Cohort</Th>
                    <Th>Case status</Th>
                    <Th align="right">Cases</Th>
                    <Th align="right">Mean TAT (h)</Th>
                    <Th align="right">Median TAT (h)</Th>
                    <Th align="right">P90 TAT (h)</Th>
                  </tr>
                </THead>
                <TBody>
                  {outcomeTable.data.items.map((row, index) => (
                    <tr
                      key={`${row.feature}-${row.cohort}-${row.case_status}-${index}`}
                      className="hover:bg-slate-50/70"
                    >
                      <Td>
                        <FeaturePill>{row.feature}</FeaturePill>
                      </Td>
                      <Td className="font-medium text-slate-900">
                        {row.cohort}
                      </Td>
                      <Td>
                        <OutcomeStatusBadge status={row.case_status} />
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.case_count)}
                      </Td>
                      <Td align="right" numeric>
                        {row.mean_tat_hours === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatHours(row.mean_tat_hours, 2)
                        )}
                      </Td>
                      <Td align="right" numeric className="font-semibold text-slate-900">
                        {row.median_tat_hours === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatHours(row.median_tat_hours, 2)
                        )}
                      </Td>
                      <Td align="right" numeric>
                        {row.p90_tat_hours === null ? (
                          <NullValue title={TAT_SUPPRESSION_TITLE} />
                        ) : (
                          formatHours(row.p90_tat_hours, 2)
                        )}
                      </Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
              <Pagination
                offset={outcomeOffset}
                limit={outcomeLimit}
                total={outcomeTable.data.total}
                limitOptions={[10, 25, 50, 100]}
                onOffsetChange={setOutcomeOffset}
                onLimitChange={(next) => {
                  setOutcomeLimit(next);
                  setOutcomeOffset(0);
                }}
              />
            </>
          )}
        </SectionCard>

        <InfoNote tone="amber">
          Cohort and outcome tables are internal aggregate reports. Counts of
          outcomes within a supported cohort can still be small. These are
          retrospective associations, not estimated treatment effects or
          lending decisions.
        </InfoNote>
      </div>
    </>
  );
}
