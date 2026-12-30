"use client";

import { useState } from "react";
import {
  Download,
  ExternalLink,
  Image as ImageIcon,
  RefreshCw,
} from "lucide-react";

import { Button, buttonStyles } from "@/components/ui/button";
import { ErrorPanel, LoadingSpinner } from "@/components/ui/states";
import { useSvgVisual } from "@/lib/hooks";
import { cn } from "@/lib/cn";
import { Tabs } from "@/components/ui/tabs";
import { visualCatalog, visualLabel } from "@/lib/nav";

export function VisualViewer({
  runId,
  visualIds,
  className,
}: {
  runId: string;
  visualIds: readonly string[];
  className?: string;
}) {
  const [selected, setSelected] = useState<string>(visualIds[0] ?? "");
  const visual = useSvgVisual(runId, selected);
  const meta = visualCatalog[selected];

  if (visualIds.length === 0) return null;

  return (
    <div className={cn("space-y-4", className)}>
      <Tabs
        tabs={visualIds.map((id) => ({ id, label: visualLabel(id) }))}
        value={selected}
        onChange={setSelected}
        ariaLabel="Process visualizations"
      >
        <div className="rounded-xl border border-slate-200 bg-white">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-4 py-3">
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-900">
                {meta?.label ?? selected}
              </p>
              <p className="mt-0.5 text-xs leading-5 text-slate-500">
                {meta?.description ??
                  "Sanitized static aggregate visualization from the report bundle."}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              {visual.url && (
                <>
                  <a
                    href={visual.url}
                    target="_blank"
                    rel="noreferrer"
                    className={buttonStyles({ variant: "secondary", size: "sm" })}
                  >
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                    Open
                  </a>
                  <a
                    href={visual.url}
                    download={`${runId}-${selected}.svg`}
                    className={buttonStyles({ variant: "secondary", size: "sm" })}
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    SVG
                  </a>
                </>
              )}
            </div>
          </div>

          <div className="relative flex min-h-[340px] items-center justify-center overflow-auto bg-slate-50/60 p-4 sm:p-6">
            {visual.isLoading && (
              <div
                className="flex flex-col items-center gap-2 text-sm text-slate-500"
                role="status"
              >
                <LoadingSpinner className="h-5 w-5 text-indigo-600" />
                Loading sanitized visualization…
              </div>
            )}
            {!visual.isLoading && visual.error && (
              <ErrorPanel
                error={visual.error}
                onRetry={visual.reload}
                title="Could not load visualization"
                className="w-full max-w-xl"
              />
            )}
            {!visual.isLoading && !visual.error && visual.url && (
              // The SVG is fetched as a same-origin blob from the sanitizing proxy,
              // then rendered as an image rather than injected as inline markup.
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={visual.url}
                alt={`${meta?.label ?? selected} for ${runId}`}
                className="mx-auto h-auto max-h-[680px] w-auto max-w-full rounded-lg bg-white shadow-sm ring-1 ring-slate-200"
              />
            )}
            {!visual.isLoading && !visual.error && !visual.url && (
              <div className="flex flex-col items-center gap-3 text-sm text-slate-500">
                <ImageIcon className="h-5 w-5" aria-hidden="true" />
                Visualization unavailable.
                <Button size="sm" variant="secondary" onClick={visual.reload}>
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  Retry
                </Button>
              </div>
            )}
          </div>
        </div>
      </Tabs>
      <p className="text-[11px] leading-5 text-slate-400">
        Static, sanitized aggregate map. It may contain rare transitions and is
        not covered by per-row small-cohort filtering; keep it internal.
      </p>
    </div>
  );
}
