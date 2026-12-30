import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowRight, Clock3, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { buttonStyles } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { InfoNote } from "@/components/ui/misc";

interface PlannedCapability {
  title: string;
  description: string;
}

export function PlannedFeature({
  eyebrow,
  title,
  description,
  icon,
  capabilities,
  prerequisites,
  boundary,
}: {
  eyebrow: string;
  title: string;
  description: string;
  icon: ReactNode;
  capabilities: PlannedCapability[];
  prerequisites: string[];
  boundary: ReactNode;
}) {
  return (
    <>
      <PageHeader
        eyebrow={eyebrow}
        title={title}
        description={description}
        badges={
          <Badge tone="amber">
            <Clock3 className="h-3 w-3" aria-hidden="true" />
            Planned
          </Badge>
        }
        actions={
          <Link href="/" className={buttonStyles({ variant: "secondary", size: "sm" })}>
            Browse available report runs
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        }
      />

      <div className="space-y-6">
        <section className="overflow-hidden rounded-2xl border border-dashed border-slate-300 bg-white/70">
          <div className="flex flex-col gap-4 p-6 sm:flex-row sm:items-start sm:p-8">
            <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-slate-900 text-white shadow-sm">
              {icon}
            </span>
            <div className="min-w-0">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-amber-700">
                Not implemented yet
              </p>
              <h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-900">
                This view is reserved for a validated contract
              </h2>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-500">
                The implemented dashboard is intentionally limited to
                report-backed process-mining aggregates. This roadmap page does
                not call prediction, case-level or simulation APIs because no
                validated endpoints exist yet.
              </p>
            </div>
          </div>
        </section>

        <div className="grid gap-5 lg:grid-cols-3">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] lg:col-span-2">
            <h2 className="text-base font-semibold tracking-tight text-slate-900">
              Planned capabilities
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              {capabilities.map((capability) => (
                <div
                  key={capability.title}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-4"
                >
                  <h3 className="text-sm font-semibold text-slate-800">
                    {capability.title}
                  </h3>
                  <p className="mt-1.5 text-xs leading-5 text-slate-500">
                    {capability.description}
                  </p>
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-indigo-600" aria-hidden="true" />
              <h2 className="text-base font-semibold tracking-tight text-slate-900">
                Entry prerequisites
              </h2>
            </div>
            <ul className="mt-3 space-y-2.5">
              {prerequisites.map((item) => (
                <li
                  key={item}
                  className="flex gap-2 text-xs leading-5 text-slate-600"
                >
                  <span
                    className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400"
                    aria-hidden="true"
                  />
                  {item}
                </li>
              ))}
            </ul>
          </section>
        </div>

        <InfoNote tone="amber">
          <strong>Scope boundary:</strong> {boundary}
        </InfoNote>
      </div>
    </>
  );
}
