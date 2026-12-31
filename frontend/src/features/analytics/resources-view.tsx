"use client";

import { useState } from "react";

import { RankedBars } from "@/components/charts/ranked-bars";
import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { InfoNote, ScopeBanner } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import {
  EmptyPanel,
  ErrorPanel,
  TableLoading,
} from "@/components/ui/states";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatNumber, formatPercent } from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import type {
  AggregatePage,
  HandoffRow,
  ResourceActivityRow,
} from "@/lib/types";

export function ResourcesView() {
  const runId = useRunId();
  const [activityOffset, setActivityOffset] = useState(0);
  const [activityLimit, setActivityLimit] = useState(25);
  const [handoffOffset, setHandoffOffset] = useState(0);
  const [handoffLimit, setHandoffLimit] = useState(25);

  const chart = useAnalytics<AggregatePage<ResourceActivityRow>>(
    runId
      ? withQuery(runPath(runId, "/resource-summary"), { offset: 0, limit: 8 })
      : null,
  );
  const activities = useAnalytics<AggregatePage<ResourceActivityRow>>(
    runId
      ? withQuery(runPath(runId, "/resource-summary"), {
          offset: activityOffset,
          limit: activityLimit,
        })
      : null,
  );
  const handoffs = useAnalytics<AggregatePage<HandoffRow>>(
    runId
      ? withQuery(runPath(runId, "/resource-handoffs"), {
          offset: handoffOffset,
          limit: handoffLimit,
        })
      : null,
  );

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Recorded resources"
        title="Resource activity & handoffs"
        description="Activity-level resource counts and adjacent-event resource changes from retrospective records. Individual resource identifiers are never exposed."
        badges={<Badge tone="indigo">Retrospective full log</Badge>}
      />
      <ScopeBanner scope="retrospective_full_log" />

      <div className="space-y-6">
        <SectionCard
          title="Recorded events by activity"
          description="Top activities by recorded event count, with assigned-event and distinct-case context."
        >
          {chart.error && <ErrorPanel error={chart.error} onRetry={chart.reload} />}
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
              color="indigo"
              items={[...chart.data.items]
                .sort((a, b) => b.event_count - a.event_count)
                .map((row) => ({
                  label: row.activity,
                  value: row.event_count,
                  displayValue: `${formatNumber(row.event_count)} events`,
                  sublabel: `${formatNumber(row.assigned_events)} assigned · ${formatNumber(row.unique_cases)} cases · ${formatNumber(row.unique_resources)} recorded resource IDs`,
                }))}
              emptyLabel="No resource activity aggregates meet the support threshold."
            />
          )}
        </SectionCard>

        <SectionCard
          title="Activity resource summary"
          description="Counts of events, assigned events, distinct recorded resource identifiers and cases per activity."
          contentClassName="p-0"
        >
          {activities.error && (
            <div className="p-5">
              <ErrorPanel error={activities.error} onRetry={activities.reload} />
            </div>
          )}
          {!activities.error && !activities.data && (
            <TableLoading rows={6} cols={5} />
          )}
          {activities.data && activities.data.items.length === 0 && (
            <EmptyPanel
              title="No activity resource summaries"
              description="No activity rows meet the minimum case-support threshold."
            />
          )}
          {activities.data && activities.data.items.length > 0 && (
            <>
              <Table minWidthClassName="min-w-[760px]">
                <THead>
                  <tr>
                    <Th>Activity</Th>
                    <Th align="right">Events</Th>
                    <Th align="right">Assigned events</Th>
                    <Th align="right">Recorded resource IDs</Th>
                    <Th align="right">Cases</Th>
                  </tr>
                </THead>
                <TBody>
                  {activities.data.items.map((row) => (
                    <tr key={row.activity} className="hover:bg-slate-50/70">
                      <Td className="font-medium text-slate-900">
                        {row.activity}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.event_count)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.assigned_events)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.unique_resources)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.unique_cases)}
                      </Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
              <Pagination
                offset={activityOffset}
                limit={activityLimit}
                total={activities.data.total}
                onOffsetChange={setActivityOffset}
                onLimitChange={(next) => {
                  setActivityLimit(next);
                  setActivityOffset(0);
                }}
              />
            </>
          )}
        </SectionCard>

        <SectionCard
          title="Adjacent-event resource changes"
          description="Only transitions with comparable-case support of at least 10 and either zero or at least 10 handoff cases are exposed."
          contentClassName="p-0"
        >
          {handoffs.error && (
            <div className="p-5">
              <ErrorPanel error={handoffs.error} onRetry={handoffs.reload} />
            </div>
          )}
          {!handoffs.error && !handoffs.data && (
            <TableLoading rows={6} cols={7} />
          )}
          {handoffs.data && handoffs.data.items.length === 0 && (
            <EmptyPanel
              title="No supported resource handoffs"
              description="No adjacent-event resource changes meet the distinct-case support rule."
            />
          )}
          {handoffs.data && handoffs.data.items.length > 0 && (
            <>
              <Table minWidthClassName="min-w-[1020px]">
                <THead>
                  <tr>
                    <Th>From activity</Th>
                    <Th>To activity</Th>
                    <Th align="right">Comparable transitions</Th>
                    <Th align="right">Handoff count</Th>
                    <Th align="right">Comparable cases</Th>
                    <Th align="right">Handoff cases</Th>
                    <Th align="right">Handoff rate</Th>
                  </tr>
                </THead>
                <TBody>
                  {handoffs.data.items.map((row) => (
                    <tr
                      key={`${row.activity}-${row.next_activity}`}
                      className="hover:bg-slate-50/70"
                    >
                      <Td className="font-medium text-slate-900">
                        {row.activity}
                      </Td>
                      <Td className="font-medium text-slate-900">
                        {row.next_activity}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.comparable_transitions)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.handoff_count)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.comparable_cases)}
                      </Td>
                      <Td align="right" numeric>
                        {formatNumber(row.handoff_cases)}
                      </Td>
                      <Td align="right" numeric>
                        <span className="inline-flex items-center justify-end gap-2">
                          <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:inline-block">
                            <span
                              className="block h-full rounded-full bg-violet-500"
                              style={{
                                width: `${Math.min(100, row.handoff_rate_pct)}%`,
                              }}
                            />
                          </span>
                          <span className="font-semibold text-slate-900">
                            {formatPercent(row.handoff_rate_pct, 2)}
                          </span>
                        </span>
                      </Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
              <Pagination
                offset={handoffOffset}
                limit={handoffLimit}
                total={handoffs.data.total}
                onOffsetChange={setHandoffOffset}
                onLimitChange={(next) => {
                  setHandoffLimit(next);
                  setHandoffOffset(0);
                }}
              />
            </>
          )}
        </SectionCard>

        <InfoNote tone="amber">
          Recorded event counts do not establish working hours, utilization,
          headcount, service duration or available staffing. A resource change
          rate is the fraction of comparable adjacent transitions, not a
          workload measure, and should be treated as an investigation candidate.
        </InfoNote>
      </div>
    </>
  );
}
