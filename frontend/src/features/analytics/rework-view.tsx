"use client";

import { useState } from "react";

import { RankedBars } from "@/components/charts/ranked-bars";
import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { InfoNote, NullValue, ScopeBanner } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import {
  EmptyPanel,
  ErrorPanel,
  TableLoading,
} from "@/components/ui/states";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { Tabs } from "@/components/ui/tabs";
import { formatNumber, formatPercent } from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import type { AggregatePage, LifecycleRow, RepeatRow } from "@/lib/types";

type ReworkKind = "application" | "work_schedule";

const kindLabels: Record<ReworkKind, string> = {
  application: "Application repeats",
  work_schedule: "Work-schedule repeats",
};

function KindSection({
  runId,
  kind,
  onKindChange,
}: {
  runId: string;
  kind: ReworkKind;
  onKindChange: (kind: ReworkKind) => void;
}) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);

  const chart = useAnalytics<AggregatePage<RepeatRow>>(
    withQuery(runPath(runId, "/rework"), { kind, offset: 0, limit: 8 }),
  );
  const table = useAnalytics<AggregatePage<RepeatRow>>(
    withQuery(runPath(runId, "/rework"), { kind, offset, limit }),
  );

  return (
    <div className="space-y-6">
      <SectionCard
        title="Repeat activity diagnostics"
        description="Repeated cases with nonzero support below the API threshold are omitted. Rates use affected cases as the denominator."
      >
        <Tabs
          ariaLabel="Rework kind"
          value={kind}
          onChange={(next) => {
            setOffset(0);
            onKindChange(next);
          }}
          tabs={[
            { id: "application", label: "Application repeats" },
            { id: "work_schedule", label: "Work-schedule repeats" },
          ]}
        >
          <div className="mt-5">
            <h3 className="text-sm font-semibold text-slate-900">
              Highest repeat rates · {kindLabels[kind].toLowerCase()}
            </h3>
            <div className="mt-4">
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
                  color="rose"
                  unit="%"
                  items={chart.data.items.map((row) => ({
                    label: row.activity,
                    value: row.repeat_rate_pct,
                    displayValue: formatPercent(row.repeat_rate_pct, 1),
                    sublabel: `${formatNumber(row.repeated_cases)} of ${formatNumber(row.affected_cases)} affected cases repeated · max ${formatNumber(row.max_occurrences)} occurrences`,
                  }))}
                  maxValue={100}
                  emptyLabel="No repeated activities meet the support threshold for this kind."
                />
              )}
            </div>
          </div>

          <div className="mt-6 overflow-hidden rounded-xl border border-slate-200">
            {table.error && (
              <div className="p-5">
                <ErrorPanel error={table.error} onRetry={table.reload} />
              </div>
            )}
            {!table.error && !table.data && (
              <TableLoading rows={6} cols={7} />
            )}
            {table.data && table.data.items.length === 0 && (
              <EmptyPanel
                title="No repeat rows"
                description="No repeated activities meet the minimum repeated-case support threshold."
              />
            )}
            {table.data && table.data.items.length > 0 && (
              <>
                <Table minWidthClassName="min-w-[920px]">
                  <THead>
                    <tr>
                      <Th>Activity</Th>
                      <Th align="right">Affected cases</Th>
                      <Th align="right">Total occurrences</Th>
                      <Th align="right">Repeated cases</Th>
                      <Th align="right">Extra occurrences</Th>
                      <Th align="right">Max occurrences</Th>
                      <Th align="right">Repeat rate</Th>
                    </tr>
                  </THead>
                  <TBody>
                    {table.data.items.map((row) => (
                      <tr key={row.activity} className="hover:bg-slate-50/70">
                        <Td className="font-medium text-slate-900">
                          {row.activity}
                        </Td>
                        <Td align="right" numeric>
                          {formatNumber(row.affected_cases)}
                        </Td>
                        <Td align="right" numeric>
                          {formatNumber(row.total_occurrences)}
                        </Td>
                        <Td align="right" numeric>
                          {formatNumber(row.repeated_cases)}
                        </Td>
                        <Td align="right" numeric>
                          {formatNumber(row.extra_occurrences)}
                        </Td>
                        <Td align="right" numeric>
                          {formatNumber(row.max_occurrences)}
                        </Td>
                        <Td align="right" numeric>
                          <span className="inline-flex items-center justify-end gap-2">
                            <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:inline-block">
                              <span
                                className="block h-full rounded-full bg-rose-500"
                                style={{
                                  width: `${Math.min(100, row.repeat_rate_pct)}%`,
                                }}
                              />
                            </span>
                            <span className="font-semibold text-slate-900">
                              {formatPercent(row.repeat_rate_pct, 2)}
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
                  total={table.data.total}
                  onOffsetChange={setOffset}
                  onLimitChange={(next) => {
                    setLimit(next);
                    setOffset(0);
                  }}
                />
              </>
            )}
          </div>
        </Tabs>
      </SectionCard>

      {kind === "work_schedule" && (
        <InfoNote tone="amber">
          Work-schedule repeats count repeated schedule events for an activity.
          They are candidates for investigation, not counts of individual
          lifecycle records or proof of unnecessary work.
        </InfoNote>
      )}
    </div>
  );
}

function LifecycleTable({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(10);
  const query = useAnalytics<AggregatePage<LifecycleRow>>(
    withQuery(runPath(runId, "/lifecycle"), { offset, limit }),
  );

  return (
    <SectionCard
      title="Lifecycle transition counts"
      description="Recorded activity and lifecycle combinations. Use this context to distinguish application events from work-schedule lifecycle rows."
      contentClassName="p-0"
    >
      {query.error && (
        <div className="p-5">
          <ErrorPanel error={query.error} onRetry={query.reload} />
        </div>
      )}
      {!query.error && !query.data && <TableLoading rows={5} cols={4} />}
      {query.data && query.data.items.length === 0 && (
        <EmptyPanel
          title="No lifecycle rows"
          description="No lifecycle combinations meet the minimum case-support threshold."
        />
      )}
      {query.data && query.data.items.length > 0 && (
        <>
          <Table minWidthClassName="min-w-[560px]">
            <THead>
              <tr>
                <Th>Activity</Th>
                <Th>Lifecycle transition</Th>
                <Th align="right">Events</Th>
                <Th align="right">Cases</Th>
              </tr>
            </THead>
            <TBody>
              {query.data.items.map((row, index) => (
                <tr
                  key={`${row.activity}-${row.lifecycle ?? "none"}-${index}`}
                  className="hover:bg-slate-50/70"
                >
                  <Td className="font-medium text-slate-900">{row.activity}</Td>
                  <Td>
                    {row.lifecycle ? (
                      <span className="font-mono text-xs text-slate-600">
                        {row.lifecycle}
                      </span>
                    ) : (
                      <NullValue label="None recorded" title="No lifecycle transition value was recorded for this aggregate row." />
                    )}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.event_count)}
                  </Td>
                  <Td align="right" numeric>
                    {formatNumber(row.case_count)}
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

export function ReworkView() {
  const runId = useRunId();
  const [kind, setKind] = useState<ReworkKind>("application");

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Diagnosis"
        title="Rework & repeats"
        description="Identify repeated application activities and repeated work-schedule lifecycle rows from the retrospective full log."
        badges={<Badge tone="indigo">Retrospective full log</Badge>}
      />
      <ScopeBanner scope="retrospective_full_log">
        Repeat diagnostics describe observed history. Repeated work-schedule
        rows can reflect lifecycle or scheduling behavior and are candidates for
        investigation, not confirmed rework.
      </ScopeBanner>

      <div className="space-y-6">
        <KindSection
          runId={runId}
          kind={kind}
          onKindChange={setKind}
        />
        <LifecycleTable runId={runId} />
      </div>
    </>
  );
}
