"use client";

import { Badge } from "@/components/ui/badge";
import { SectionCard } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { DefinitionList, InfoNote } from "@/components/ui/misc";
import { ErrorPanel, LoadingPanel } from "@/components/ui/states";
import { formatDateTimeUtc, formatNumber } from "@/lib/format";
import { useAnalytics, useRunId } from "@/lib/hooks";
import { runPath } from "@/lib/api";
import type { ReportMetadata } from "@/lib/types";

const endpointGroups = [
  {
    label: "Discovery",
    endpoints: "/summary, /activities, /variants, /transitions, /lifecycle",
  },
  {
    label: "Diagnosis & impact",
    endpoints:
      "/bottlenecks, /rework, /impact, /impact/by-outcome",
  },
  {
    label: "Model & resources",
    endpoints:
      "/conformance, /deviations, /resource-summary, /resource-handoffs",
  },
  {
    label: "Metadata & visuals",
    endpoints: "/metadata, /visuals, /visuals/{visual_id}",
  },
] as const;

export function MetadataView() {
  const runId = useRunId();
  const metadata = useAnalytics<ReportMetadata>(
    runId ? runPath(runId, "/metadata") : null,
  );

  if (!runId) return null;

  return (
    <>
      <PageHeader
        eyebrow="Report contract"
        title="Report metadata"
        description="Run identity, contract version, report inventory count and the approved visualization catalog."
        badges={
          <>
            <Badge tone="slate" className="font-mono text-[10px]">
              {runId}
            </Badge>
            {metadata.data && (
              <Badge tone="indigo">
                Contract v{metadata.data.report_contract_version}
              </Badge>
            )}
          </>
        }
      />

      {metadata.error && (
        <ErrorPanel
          error={metadata.error}
          onRetry={metadata.reload}
          title="Could not load report metadata"
        />
      )}
      {!metadata.error && !metadata.data && <LoadingPanel rows={4} />}

      {metadata.data && (
        <div className="space-y-6">
          <SectionCard
            title="Run identity"
            description="Allowlisted manifest fields exposed by the report-backed API."
          >
            <DefinitionList
              columns={4}
              items={[
                { label: "Run ID", value: metadata.data.run_id },
                {
                  label: "Report contract version",
                  value: metadata.data.report_contract_version,
                },
                {
                  label: "Generated at (UTC)",
                  value: formatDateTimeUtc(metadata.data.generated_at_utc),
                },
                {
                  label: "Manifest output files",
                  value: formatNumber(metadata.data.output_file_count),
                },
                {
                  label: "Minimum case support",
                  value: formatNumber(metadata.data.minimum_case_support),
                  hint: "Rows below this support are omitted or suppressed by the API.",
                },
              ]}
            />
          </SectionCard>

          <SectionCard
            title="Approved visualization catalog"
            description="Named static SVG exports available through the sanitizing proxy. Fetching happens as a blob; original XML is never injected inline."
          >
            <div className="flex flex-wrap gap-2">
              {metadata.data.visual_ids.map((id) => (
                <Badge key={id} tone="indigo" className="font-mono text-[10px]">
                  {id}
                </Badge>
              ))}
            </div>
          </SectionCard>

          <SectionCard
            title="Exposed API surface"
            description="The dashboard talks only to the read-only process-mining aggregate routes through its server-side proxy."
          >
            <div className="grid gap-3 sm:grid-cols-2">
              {endpointGroups.map((group) => (
                <div
                  key={group.label}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                >
                  <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    {group.label}
                  </p>
                  <p className="mt-1.5 break-words font-mono text-xs leading-5 text-slate-700">
                    {group.endpoints}
                  </p>
                </div>
              ))}
            </div>
          </SectionCard>

          <InfoNote tone="amber">
            Metadata confirms only the manifest fields shown here. Each selected
            report is validated and checksum-checked on request; this page does
            not independently audit every artifact in the bundle. Individual
            case records, raw resource identifiers,{" "}
            <code className="font-mono">resource_workload.csv</code>,{" "}
            <code className="font-mono">case_conformance.csv</code> and{" "}
            <code className="font-mono">handoff_durations.csv</code> are not
            exposed.
          </InfoNote>

          <details className="group rounded-2xl border border-slate-200 bg-white shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
            <summary className="flex cursor-pointer items-center justify-between gap-3 px-5 py-4 text-sm font-semibold text-slate-800 sm:px-6">
              Raw metadata response
              <span className="text-xs font-normal text-slate-400 group-open:hidden">
                Show JSON
              </span>
              <span className="hidden text-xs font-normal text-slate-400 group-open:inline">
                Hide JSON
              </span>
            </summary>
            <div className="border-t border-slate-100 p-5 sm:p-6">
              <pre className="scrollbar-thin overflow-x-auto rounded-xl bg-slate-950 p-4 font-mono text-xs leading-6 text-slate-100">
                {JSON.stringify(metadata.data, null, 2)}
              </pre>
            </div>
          </details>
        </div>
      )}
    </>
  );
}
