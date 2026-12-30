"use client";

import { useState, type FormEvent } from "react";
import { Filter, Search, X } from "lucide-react";

import { VisualViewer } from "@/components/analytics/visual-viewer";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
import { Tabs } from "@/components/ui/tabs";
import {
  formatDecimal,
  formatNumber,
  formatPercent,
} from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath, withQuery } from "@/lib/api";
import { dfgVisualIds } from "@/lib/nav";
import type {
  ActivityRow,
  AggregatePage,
  LifecycleRow,
  TransitionRow,
  VariantRow,
} from "@/lib/types";

type ProcessTab = "variants" | "activities" | "transitions" | "lifecycle";
type VariantSort = "report_order" | "case_count_desc" | "case_count_asc";

function ActivitiesTab({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);
  const query = useAnalytics<AggregatePage<ActivityRow>>(
    withQuery(runPath(runId, "/activities"), { offset, limit }),
  );

  if (query.error) {
    return <ErrorPanel error={query.error} onRetry={query.reload} />;
  }
  if (query.isLoading || !query.data) {
    return (
      <div className="rounded-xl border border-slate-200">
        <TableLoading rows={6} cols={3} />
      </div>
    );
  }
  if (query.data.items.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200">
        <EmptyPanel
          title="No activities to show"
          description="No activities met the minimum case-support threshold."
        />
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200">
      <Table minWidthClassName="min-w-[560px]">
        <THead>
          <tr>
            <Th>Activity</Th>
            <Th align="right">Events</Th>
            <Th align="right">Cases</Th>
          </tr>
        </THead>
        <TBody>
          {query.data.items.map((row) => (
            <tr key={row.activity} className="hover:bg-slate-50/70">
              <Td className="font-medium text-slate-900">
                <span className="break-words">{row.activity}</span>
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
    </div>
  );
}

function VariantsTab({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);
  const [sort, setSort] = useState<VariantSort>("case_count_desc");
  const [activityInput, setActivityInput] = useState("");
  const [activityFilter, setActivityFilter] = useState("");

  const query = useAnalytics<AggregatePage<VariantRow>>(
    withQuery(runPath(runId, "/variants"), {
      offset,
      limit,
      sort,
      activity: activityFilter || undefined,
    }),
  );

  function applyFilter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setOffset(0);
    setActivityFilter(activityInput.trim());
  }

  function clearFilter() {
    setActivityInput("");
    setActivityFilter("");
    setOffset(0);
  }

  const filters = (
    <div className="flex flex-col gap-2 border-b border-slate-200 bg-slate-50/60 p-3 sm:flex-row sm:items-center sm:justify-between">
      <form onSubmit={applyFilter} className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
        <label htmlFor="variant-activity-filter" className="sr-only">
          Filter variants by exact activity name
        </label>
        <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            id="variant-activity-filter"
            type="text"
            value={activityInput}
            onChange={(event) => setActivityInput(event.target.value)}
            placeholder="Exact activity, e.g. A_Validating"
            maxLength={200}
            className="h-9 w-full rounded-lg border border-slate-200 bg-white pl-9 pr-3 text-xs text-slate-800 shadow-sm placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100"
          />
        </div>
        <Button type="submit" size="sm" variant="secondary">
          <Filter className="h-3.5 w-3.5" aria-hidden="true" />
          Filter
        </Button>
        {(activityInput || activityFilter) && (
          <Button size="sm" variant="ghost" onClick={clearFilter}>
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            Clear
          </Button>
        )}
        {activityFilter && (
          <Badge tone="indigo" className="font-mono">
            {activityFilter}
          </Badge>
        )}
      </form>
      <label className="flex shrink-0 items-center gap-2 text-xs text-slate-500">
        <span>Sort</span>
        <select
          value={sort}
          onChange={(event) => {
            setSort(event.target.value as VariantSort);
            setOffset(0);
          }}
          className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs font-medium text-slate-700 shadow-sm focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100"
        >
          <option value="case_count_desc">Most cases first</option>
          <option value="case_count_asc">Fewest cases first</option>
          <option value="report_order">Report order</option>
        </select>
      </label>
    </div>
  );

  if (query.error) {
    return <ErrorPanel error={query.error} onRetry={query.reload} />;
  }
  if (query.isLoading || !query.data) {
    return (
      <div className="rounded-xl border border-slate-200">
        {filters}
        <TableLoading rows={6} cols={4} />
      </div>
    );
  }
  if (query.data.items.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200">
        {filters}
        <EmptyPanel
          title="No matching supported variants"
          description={
            activityFilter
              ? `No variant with at least ${query.data.minimum_case_support} cases contains the exact activity “${activityFilter}”. Activity names are case-sensitive.`
              : "No variants met the minimum case-support threshold."
          }
        />
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200">
      {filters}
      <Table minWidthClassName="min-w-[780px]">
        <THead>
          <tr>
            <Th>Observed variant</Th>
            <Th align="right">Cases</Th>
            <Th align="right">% of all cases</Th>
            <Th align="right">Activities</Th>
          </tr>
        </THead>
        <TBody>
          {query.data.items.map((row) => (
            <tr key={row.variant} className="hover:bg-slate-50/70">
              <Td className="min-w-[300px] max-w-[560px] py-3.5">
                <span className="break-words font-mono text-xs leading-5 text-slate-700">
                  {row.variant}
                </span>
              </Td>
              <Td align="right" numeric className="font-medium text-slate-900">
                {formatNumber(row.case_count)}
              </Td>
              <Td align="right" numeric>
                <span className="inline-flex items-center justify-end gap-2">
                  <span className="hidden h-1.5 w-16 overflow-hidden rounded-full bg-slate-100 sm:inline-block">
                    <span
                      className="block h-full rounded-full bg-indigo-500"
                      style={{ width: `${Math.min(100, row.percentage)}%` }}
                    />
                  </span>
                  {formatPercent(row.percentage, 2)}
                </span>
              </Td>
              <Td align="right" numeric>
                {formatNumber(row.activity_count)}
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
    </div>
  );
}

function TransitionsTab({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);
  const query = useAnalytics<AggregatePage<TransitionRow>>(
    withQuery(runPath(runId, "/transitions"), { offset, limit }),
  );

  if (query.error) {
    return <ErrorPanel error={query.error} onRetry={query.reload} />;
  }
  if (query.isLoading || !query.data) {
    return (
      <div className="rounded-xl border border-slate-200">
        <TableLoading rows={6} cols={8} />
      </div>
    );
  }
  if (query.data.items.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200">
        <EmptyPanel
          title="No transitions to show"
          description="No transition pairs met the minimum case-support threshold."
        />
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200">
      <Table minWidthClassName="min-w-[960px]">
        <THead>
          <tr>
            <Th>From activity</Th>
            <Th>To activity</Th>
            <Th align="right">Frequency</Th>
            <Th align="right">Cases</Th>
            <Th align="right">Mean (h)</Th>
            <Th align="right">Median (h)</Th>
            <Th align="right">P90 (h)</Th>
            <Th align="right">Max (h)</Th>
          </tr>
        </THead>
        <TBody>
          {query.data.items.map((row) => (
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
                {formatNumber(row.frequency)}
              </Td>
              <Td align="right" numeric>
                {formatNumber(row.case_count)}
              </Td>
              <Td align="right" numeric>
                {formatDecimal(row.mean_hours, 2)}
              </Td>
              <Td align="right" numeric>
                {formatDecimal(row.median_hours, 2)}
              </Td>
              <Td align="right" numeric>
                {formatDecimal(row.p90_hours, 2)}
              </Td>
              <Td align="right" numeric>
                {formatDecimal(row.max_hours, 2)}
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
    </div>
  );
}

function LifecycleTab({ runId }: { runId: string }) {
  const [offset, setOffset] = useState(0);
  const [limit, setLimit] = useState(25);
  const query = useAnalytics<AggregatePage<LifecycleRow>>(
    withQuery(runPath(runId, "/lifecycle"), { offset, limit }),
  );

  if (query.error) {
    return <ErrorPanel error={query.error} onRetry={query.reload} />;
  }
  if (query.isLoading || !query.data) {
    return (
      <div className="rounded-xl border border-slate-200">
        <TableLoading rows={6} cols={4} />
      </div>
    );
  }
  if (query.data.items.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200">
        <EmptyPanel
          title="No lifecycle rows to show"
          description="No lifecycle aggregates met the minimum case-support threshold."
        />
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200">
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
                  <span className="text-xs text-slate-400">Not recorded</span>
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
    </div>
  );
}

export function ProcessView() {
  const runId = useRunId();
  const [tab, setTab] = useState<ProcessTab>("variants");

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Discovery"
        title="Process map & variants"
        description="Inspect observed loan workflows, activity frequencies, variants and directly-follows transitions from the retrospective full event log."
        badges={<Badge tone="indigo">Retrospective full log</Badge>}
      />
      <ScopeBanner scope="retrospective_full_log">
        Counts and elapsed durations describe the historical full log, including
        work recorded after the decision endpoint. They do not represent future
        predictions or causal effects.
      </ScopeBanner>

      <div className="space-y-6">
        <SectionCard
          title="Process maps"
          description="Static, sanitized visualizations published with the approved report bundle. Select a view to inspect it."
        >
          <VisualViewer runId={runId} visualIds={dfgVisualIds} />
        </SectionCard>

        <SectionCard
          title="Process tables"
          description="Tables retain report order unless sorted. Rows below the API minimum case support are removed before filtering and pagination."
        >
          <Tabs
            ariaLabel="Process data tables"
            value={tab}
            onChange={setTab}
            tabs={[
              { id: "variants", label: "Variants" },
              { id: "activities", label: "Activities" },
              { id: "transitions", label: "Transitions" },
              { id: "lifecycle", label: "Lifecycle" },
            ]}
          >
            {tab === "variants" && <VariantsTab runId={runId} />}
            {tab === "activities" && <ActivitiesTab runId={runId} />}
            {tab === "transitions" && <TransitionsTab runId={runId} />}
            {tab === "lifecycle" && <LifecycleTab runId={runId} />}
          </Tabs>
          <p className="mt-3 text-[11px] leading-5 text-slate-400">
            Variant percentage is relative to all observed cases, not only the
            visible page or filtered subset. Activity filtering is exact and
            case-sensitive.
          </p>
        </SectionCard>
      </div>
    </>
  );
}
