"use client";

import { useState } from "react";

import { RankedBars } from "@/components/charts/ranked-bars";
import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { ScopeBanner } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import {
  EmptyPanel,
  ErrorPanel,
  TableLoading,
} from "@/components/ui/states";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDecimal, formatHours, formatNumber } from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import type { AggregatePage, BottleneckRow } from "@/lib/types";

export function BottlenecksView() {
  const runId = useRunId();
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);

  const chart = useAnalytics<AggregatePage<BottleneckRow>>(
    runId
      ? withQuery(runPath(runId, "/bottlenecks"), { offset: 0, limit: 8 })
      : null,
  );
  const table = useAnalytics<AggregatePage<BottleneckRow>>(
    runId
      ? withQuery(runPath(runId, "/bottlenecks"), { offset, limit })
      : null,
  );

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Diagnosis"
        title="Bottleneck candidates"
        description="Transitions ranked by observed elapsed gap. Candidates are investigation priorities, not additive waiting time or labor cost."
        badges={<Badge tone="indigo">Retrospective full log</Badge>}
      />
      <ScopeBanner scope="retrospective_full_log" />

      <div className="space-y-6">
        <SectionCard
          title="Median elapsed gap by transition"
          description="Top supported transition pairs from the report, showing median elapsed hours and p90 context."
        >
          {chart.error && (
            <ErrorPanel error={chart.error} onRetry={chart.reload} />
          )}
          {!chart.error && !chart.data && (
            <div className="space-y-4">
              {Array.from({ length: 5 }).map((_, index) => (
                <div
                  key={index}
                  className="h-11 animate-pulse rounded-lg bg-slate-100"
                />
              ))}
            </div>
          )}
          {chart.data && (
            <RankedBars
              color="amber"
              unit="h"
              items={chart.data.items.map((row) => ({
                label: `${row.activity} → ${row.next_activity}`,
                value: row.median_hours,
                displayValue: formatHours(row.median_hours, 1),
                sublabel: `${formatNumber(row.frequency)} transitions · ${formatNumber(row.case_count)} cases · mean ${formatHours(row.mean_hours, 1)} · p90 ${formatHours(row.p90_hours, 1)}`,
              }))}
              emptyLabel="No bottleneck candidates meet the support threshold."
            />
          )}
          {chart.data && chart.data.items.length > 0 && (
            <p className="mt-4 text-[11px] leading-5 text-slate-400">
              Minimum case support: {chart.data.minimum_case_support}. Elapsed
              gaps are measured between adjacent recorded events and can overlap
              across cases.
            </p>
          )}
        </SectionCard>

        <SectionCard
          title="Candidate transition table"
          description="Rank columns show the report's ordering for median and p90 delay candidates. Aggregate elapsed hours sum observed gaps across cases and are not additive waiting time."
          contentClassName="p-0"
        >
          {table.error && (
            <div className="p-5">
              <ErrorPanel error={table.error} onRetry={table.reload} />
            </div>
          )}
          {!table.error && !table.data && (
            <TableLoading rows={7} cols={10} />
          )}
          {table.data && table.data.items.length === 0 && (
            <EmptyPanel
              title="No bottleneck candidates"
              description="The report has no transition pairs above the minimum case-support threshold."
            />
          )}
          {table.data && table.data.items.length > 0 && (
            <>
              <Table minWidthClassName="min-w-[1320px]">
                <THead>
                  <tr>
                    <Th>Transition</Th>
                    <Th align="right">Frequency</Th>
                    <Th align="right">Cases</Th>
                    <Th align="right">Mean (h)</Th>
                    <Th align="right">Median (h)</Th>
                    <Th align="right">P90 (h)</Th>
                    <Th align="right">Max (h)</Th>
                    <Th align="right">Aggregate elapsed (h)</Th>
                    <Th align="right">Median rank</Th>
                    <Th align="right">P90 rank</Th>
                  </tr>
                </THead>
                <TBody>
                  {table.data.items.map((row) => (
                    <tr
                      key={`${row.activity}-${row.next_activity}`}
                      className="hover:bg-slate-50/70"
                    >
                      <Td className="font-medium text-slate-900">
                        <span className="inline-flex flex-wrap items-center gap-1.5">
                          <span>{row.activity}</span>
                          <span className="text-slate-400" aria-hidden="true">
                            →
                          </span>
                          <span>{row.next_activity}</span>
                        </span>
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.frequency)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.case_count)}
                      </Td>
                      <Td align="right" numeric>
                        {formatDecimal(row.mean_hours, 2)}
                      </Td>
                      <Td align="right" numeric className="font-semibold text-slate-900">
                        {formatDecimal(row.median_hours, 2)}
                      </Td>
                      <Td align="right" numeric>
                        {formatDecimal(row.p90_hours, 2)}
                      </Td>
                      <Td align="right" numeric>
                        {formatDecimal(row.max_hours, 2)}
                      </Td>
                      <Td align="right" numeric>
                        {formatDecimal(row.aggregate_elapsed_hours, 1)}
                      </Td>
                      <Td align="right" numeric>
                        <span className="rounded-md bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-800">
                          #{row.median_delay_rank}
                        </span>
                      </Td>
                      <Td align="right" numeric>
                        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
                          #{row.p90_delay_rank}
                        </span>
                      </Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
              <Pagination
                offset={offset}
                limit={limit}
                total={table.data.total}
                onOffsetChange={setOffset}
                onLimitChange={(next) => {
                  setLimit(next);
                  setOffset(0);
                }}
              />
            </>
          )}
        </SectionCard>
      </div>
    </>
  );
}
