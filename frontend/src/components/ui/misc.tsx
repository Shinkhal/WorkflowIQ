import type { ReactNode } from "react";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/cn";
import { scopeCopy } from "@/lib/nav";
import type { MetricScope } from "@/lib/types";

export function ScopeBanner({
  scope,
  children,
  className,
}: {
  scope: MetricScope;
  children?: ReactNode;
  className?: string;
}) {
  const copy = scopeCopy[scope];
  return (
    <div
      className={cn(
        "mb-5 flex flex-col gap-2 rounded-xl border px-4 py-3 text-xs leading-5 sm:flex-row sm:items-start sm:gap-3",
        copy.className,
        className,
      )}
    >
      <span className="mt-0.5 inline-flex shrink-0 items-center gap-1.5 font-semibold">
        <span
          className={cn("h-1.5 w-1.5 rounded-full", copy.dotClassName)}
          aria-hidden="true"
        />
        {copy.label}
      </span>
      <p className="opacity-90">
        {children ?? copy.description}
      </p>
    </div>
  );
}

export function NullValue({
  label = "Not shown",
  title = "Suppressed or unavailable because fewer than 10 observations exist.",
}: {
  label?: string;
  title?: string;
}) {
  return (
    <span
      className="inline-flex items-center rounded-md bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-500"
      title={title}
    >
      {label}
    </span>
  );
}

export function InfoNote({
  children,
  tone = "slate",
  className,
}: {
  children: ReactNode;
  tone?: "slate" | "amber" | "indigo";
  className?: string;
}) {
  const toneClass = {
    slate: "border-slate-200 bg-slate-50 text-slate-600",
    amber: "border-amber-200 bg-amber-50/70 text-amber-900",
    indigo: "border-indigo-200 bg-indigo-50/60 text-indigo-900",
  }[tone];
  return (
    <div
      className={cn(
        "rounded-xl border px-4 py-3 text-xs leading-5",
        toneClass,
        className,
      )}
    >
      {children}
    </div>
  );
}

export function DefinitionList({
  items,
  columns = 2,
}: {
  items: Array<{ label: string; value: ReactNode; hint?: ReactNode }>;
  columns?: 2 | 3 | 4;
}) {
  const colsClass =
    columns === 4
      ? "sm:grid-cols-2 xl:grid-cols-4"
      : columns === 3
        ? "sm:grid-cols-2 lg:grid-cols-3"
        : "sm:grid-cols-2";
  return (
    <dl className={cn("grid gap-x-6 gap-y-5", colsClass)}>
      {items.map((item) => (
        <div key={item.label} className="min-w-0">
          <dt className="text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-500">
            {item.label}
          </dt>
          <dd className="mt-1 break-words text-sm font-medium text-slate-900 tabular-nums">
            {item.value}
          </dd>
          {item.hint && (
            <dd className="mt-1 text-xs leading-5 text-slate-500">{item.hint}</dd>
          )}
        </div>
      ))}
    </dl>
  );
}

export function FeaturePill({ children }: { children: ReactNode }) {
  return (
    <Badge tone="neutral" className="font-mono text-[10px]">
      {children}
    </Badge>
  );
}
