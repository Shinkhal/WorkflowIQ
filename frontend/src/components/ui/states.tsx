import type { ReactNode } from "react";
import {
  AlertTriangle,
  Inbox,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import type { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";

export function LoadingSpinner({ className }: { className?: string }) {
  return (
    <Loader2
      className={cn("h-4 w-4 animate-spin", className)}
      aria-hidden="true"
    />
  );
}

export function LoadingPanel({
  label = "Loading report data…",
  rows = 4,
  className,
}: {
  label?: string;
  rows?: number;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:p-6",
        className,
      )}
      role="status"
      aria-live="polite"
    >
      <div className="flex items-center gap-2 text-sm font-medium text-slate-600">
        <LoadingSpinner className="text-indigo-600" />
        {label}
      </div>
      <div className="mt-5 space-y-3" aria-hidden="true">
        {Array.from({ length: rows }).map((_, index) => (
          <div
            key={index}
            className="h-9 animate-pulse rounded-lg bg-slate-100"
            style={{ width: `${100 - index * 6}%` }}
          />
        ))}
      </div>
    </div>
  );
}

export function TableLoading({ rows = 6, cols = 5 }: { rows?: number; cols?: number }) {
  return (
    <div className="space-y-3 p-5 sm:p-6" role="status" aria-live="polite">
      <span className="sr-only">Loading table data…</span>
      {Array.from({ length: rows }).map((_, rowIndex) => (
        <div
          key={rowIndex}
          className="grid gap-3"
          style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}
          aria-hidden="true"
        >
          {Array.from({ length: cols }).map((__, colIndex) => (
            <div
              key={colIndex}
              className="h-6 animate-pulse rounded bg-slate-100"
            />
          ))}
        </div>
      ))}
    </div>
  );
}

interface ErrorPanelProps {
  error: ApiError;
  onRetry?: () => void;
  title?: string;
  className?: string;
}

export function ErrorPanel({
  error,
  onRetry,
  title = "Could not load report data",
  className,
}: ErrorPanelProps) {
  const isConfiguration = [401, 502, 503].includes(error.status);
  return (
    <div
      className={cn(
        "rounded-2xl border border-rose-200 bg-rose-50/60 p-5 sm:p-6",
        className,
      )}
      role="alert"
    >
      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-rose-100 text-rose-600">
          {isConfiguration ? (
            <ShieldAlert className="h-4 w-4" aria-hidden="true" />
          ) : (
            <AlertTriangle className="h-4 w-4" aria-hidden="true" />
          )}
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-rose-950">{title}</h2>
          <p className="mt-1 text-sm leading-6 text-rose-800">{error.message}</p>
          {error.status > 0 && (
            <p className="mt-2 text-xs font-medium text-rose-700/80">
              HTTP {error.status}
            </p>
          )}
          {isConfiguration && (
            <p className="mt-2 text-xs leading-5 text-rose-700">
              Confirm the FastAPI service has{" "}
              <code className="rounded bg-white/70 px-1 py-0.5 font-mono">
                WORKFLOWIQ_REPORT_RUNS
              </code>{" "}
              and{" "}
              <code className="rounded bg-white/70 px-1 py-0.5 font-mono">
                WORKFLOWIQ_ANALYTICS_TOKEN
              </code>
              , and that the frontend server has the same token plus{" "}
              <code className="rounded bg-white/70 px-1 py-0.5 font-mono">
                WORKFLOWIQ_API_URL
              </code>
              .
            </p>
          )}
          {onRetry && (
            <div className="mt-4">
              <Button size="sm" variant="secondary" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Retry
              </Button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function EmptyPanel({
  title = "No rows to show",
  description,
  icon,
  className,
}: {
  title?: string;
  description?: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center px-6 py-12 text-center",
        className,
      )}
    >
      <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-slate-100 text-slate-500">
        {icon ?? <Inbox className="h-5 w-5" aria-hidden="true" />}
      </span>
      <h3 className="mt-3 text-sm font-semibold text-slate-800">{title}</h3>
      {description && (
        <p className="mt-1 max-w-md text-xs leading-5 text-slate-500">
          {description}
        </p>
      )}
    </div>
  );
}

export function InlineError({
  error,
  onRetry,
}: {
  error: ApiError;
  onRetry?: () => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50/70 px-4 py-3 text-sm text-rose-800">
      <span>{error.message}</span>
      {onRetry && (
        <Button size="sm" variant="secondary" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}
