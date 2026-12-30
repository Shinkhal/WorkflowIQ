import { ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatNumber } from "@/lib/format";

interface PaginationProps {
  offset: number;
  limit: number;
  total: number;
  onOffsetChange: (offset: number) => void;
  onLimitChange?: (limit: number) => void;
  limitOptions?: number[];
  disabled?: boolean;
}

export function Pagination({
  offset,
  limit,
  total,
  onOffsetChange,
  onLimitChange,
  limitOptions = [10, 25, 50, 100],
  disabled = false,
}: PaginationProps) {
  const from = total === 0 ? 0 : Math.min(offset + 1, total);
  const to = Math.min(offset + limit, total);
  const currentPage = limit > 0 ? Math.floor(offset / limit) + 1 : 1;
  const totalPages = Math.max(1, Math.ceil(total / limit));
  const canGoBack = offset > 0 && !disabled;
  const canGoForward = offset + limit < total && !disabled;

  return (
    <div className="flex flex-col gap-3 border-t border-slate-100 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
        <span>
          Showing{" "}
          <span className="font-semibold text-slate-700 tabular-nums">
            {formatNumber(from)}–{formatNumber(to)}
          </span>{" "}
          of{" "}
          <span className="font-semibold text-slate-700 tabular-nums">
            {formatNumber(total)}
          </span>
        </span>
        {onLimitChange && (
          <label className="inline-flex items-center gap-1.5">
            <span>Rows</span>
            <select
              value={limit}
              disabled={disabled}
              onChange={(event) => onLimitChange(Number(event.target.value))}
              className="h-7 rounded-md border border-slate-200 bg-white px-2 text-xs font-medium text-slate-700 shadow-sm focus:border-indigo-400 focus:outline-none focus:ring-2 focus:ring-indigo-100"
              aria-label="Rows per page"
            >
              {limitOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      <div className="flex items-center gap-2">
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onOffsetChange(Math.max(0, offset - limit))}
          disabled={!canGoBack}
          aria-label="Previous page"
        >
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Previous
        </Button>
        <span className="min-w-[88px] text-center text-xs text-slate-500 tabular-nums">
          Page {currentPage} of {totalPages}
        </span>
        <Button
          size="sm"
          variant="secondary"
          onClick={() => onOffsetChange(offset + limit)}
          disabled={!canGoForward}
          aria-label="Next page"
        >
          Next
          <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Button>
      </div>
    </div>
  );
}
