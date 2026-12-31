"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BrainCircuit,
  ChevronDown,
  Database,
  FlaskConical,
  FolderSearch,
  GitBranch,
  LayoutDashboard,
  Menu,
  Repeat2,
  Route,
  Settings2,
  ShieldCheck,
  Timer,
  Workflow,
  X,
} from "lucide-react";
import { useId, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";

import { Badge } from "@/components/ui/badge";
import { useAnalytics } from "@/lib/hooks";
import { cn } from "@/lib/cn";
import type { RunList } from "@/lib/types";

const runNavItems = [
  { suffix: "", label: "Overview", icon: LayoutDashboard },
  { suffix: "process", label: "Process map", icon: Route },
  { suffix: "bottlenecks", label: "Bottlenecks", icon: Timer },
  { suffix: "rework", label: "Rework", icon: Repeat2 },
  { suffix: "impact", label: "Impact cohorts", icon: GitBranch },
  { suffix: "conformance", label: "Conformance", icon: Activity },
  { suffix: "resources", label: "Resources", icon: Database },
  { suffix: "metadata", label: "Report metadata", icon: Settings2 },
] as const;

const roadmapItems = [
  { href: "/predictions", label: "Predictions", icon: BrainCircuit, planned: false },
  { href: "/loans", label: "Case explorer", icon: FolderSearch, planned: true },
  { href: "/simulations", label: "Simulation", icon: FlaskConical, planned: true },
] as const;

function SidebarContent({
  runId,
  pathname,
  onNavigate,
}: {
  runId: string | null;
  pathname: string;
  onNavigate: () => void;
}) {
  const router = useRouter();
  const switcherId = useId();
  const runsQuery = useAnalytics<RunList>(runId ? "/process-mining/runs" : null);

  const runIds = runsQuery.data?.run_ids ?? [];
  const options =
    runId && !runIds.includes(runId) ? [runId, ...runIds] : runIds;

  function handleRunChange(nextRunId: string) {
    if (!nextRunId || nextRunId === runId) return;
    const segments = pathname.split("/").filter(Boolean);
    const section = segments.slice(2).join("/");
    router.push(
      `/runs/${encodeURIComponent(nextRunId)}${section ? `/${section}` : ""}`,
    );
    onNavigate();
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between px-5">
        <Link
          href="/"
          onClick={onNavigate}
          className="flex items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-indigo-400"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-400 to-violet-500 text-white shadow-lg shadow-indigo-950/40">
            <Workflow className="h-5 w-5" aria-hidden="true" />
          </span>
          <span>
            <span className="block text-sm font-semibold tracking-tight text-white">
              WorkflowIQ
            </span>
            <span className="block text-[10px] font-medium uppercase tracking-[0.16em] text-slate-400">
              Loan operations
            </span>
          </span>
        </Link>
      </div>

      <div className="px-4 pb-5">
        {runId ? (
          <div>
            <label
              htmlFor={switcherId}
              className="mb-1.5 block px-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400"
            >
              Approved report run
            </label>
            <div className="relative">
              <select
                id={switcherId}
                value={runId}
                onChange={(event) => handleRunChange(event.target.value)}
                disabled={runsQuery.isLoading}
                className="h-10 w-full appearance-none rounded-xl border border-white/10 bg-white/[0.06] py-2 pl-3 pr-9 font-mono text-xs text-slate-100 outline-none transition focus:border-indigo-400/60 focus:ring-2 focus:ring-indigo-400/20 disabled:opacity-60"
              >
                {options.map((option) => (
                  <option key={option} value={option} className="bg-slate-900">
                    {option}
                  </option>
                ))}
              </select>
              <ChevronDown
                className="pointer-events-none absolute right-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
            </div>
          </div>
        ) : (
          <Link
            href="/"
            onClick={onNavigate}
            className="block rounded-xl border border-white/10 bg-white/[0.04] px-3 py-2.5 text-xs text-slate-300 transition hover:bg-white/[0.08] hover:text-white"
          >
            <span className="block font-semibold text-slate-200">
              No run selected
            </span>
            <span className="mt-0.5 block text-[11px] text-slate-400">
              Choose an approved report run
            </span>
          </Link>
        )}
      </div>

      <nav
        aria-label="Primary"
        className="scrollbar-thin flex-1 overflow-y-auto px-3 pb-6"
      >
        {runId && (
          <div className="mb-6">
            <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
              Report analytics
            </p>
            <ul className="space-y-0.5">
              {runNavItems.map((item) => {
                const href = `/runs/${encodeURIComponent(runId)}${
                  item.suffix ? `/${item.suffix}` : ""
                }`;
                const active = pathname === href;
                const Icon = item.icon;
                return (
                  <li key={item.suffix}>
                    <Link
                      href={href}
                      onClick={onNavigate}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                        active
                          ? "bg-indigo-500/15 text-white ring-1 ring-inset ring-indigo-400/25"
                          : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-100",
                      )}
                    >
                      <Icon
                        className={cn(
                          "h-4 w-4 shrink-0",
                          active
                            ? "text-indigo-300"
                            : "text-slate-500 group-hover:text-slate-300",
                        )}
                        aria-hidden="true"
                      />
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        <div>
          <p className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
            Operations
          </p>
          <ul className="space-y-0.5">
            {roadmapItems.map((item) => {
              const active = pathname === item.href;
              const Icon = item.icon;
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                      active
                        ? "bg-white/[0.08] text-white"
                        : "text-slate-400 hover:bg-white/[0.05] hover:text-slate-200",
                    )}
                  >
                    <Icon
                      className="h-4 w-4 shrink-0 text-slate-500 group-hover:text-slate-300"
                      aria-hidden="true"
                    />
                    <span className="min-w-0 flex-1 truncate">{item.label}</span>
                    {item.planned && (
                      <Badge
                        tone="neutral"
                        className="bg-slate-800 text-[10px] text-slate-200 ring-white/10"
                      >
                        Planned
                      </Badge>
                    )}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      </nav>

      <div className="border-t border-white/10 px-4 py-4">
        <div className="flex items-start gap-2.5 rounded-xl bg-white/[0.04] px-3 py-2.5">
          <ShieldCheck
            className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400"
            aria-hidden="true"
          />
          <p className="text-[11px] leading-5 text-slate-400">
            Read-only internal aggregates. The API token stays on the Next.js
            server.
          </p>
        </div>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [openForPath, setOpenForPath] = useState<string | null>(null);
  const mobileOpen = openForPath === pathname;

  const match = pathname.match(/^\/runs\/([^/]+)/);
  let runId: string | null = null;
  if (match) {
    try {
      runId = decodeURIComponent(match[1]);
    } catch {
      runId = match[1];
    }
  }

  return (
    <div className="min-h-screen">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-72 border-r border-slate-800/60 bg-slate-950 lg:block">
        <SidebarContent
          runId={runId}
          pathname={pathname}
          onNavigate={() => undefined}
        />
      </aside>

      <div className="lg:pl-72">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-slate-200 bg-white px-4 lg:hidden">
          <Dialog.Root open={mobileOpen} onOpenChange={(open) => setOpenForPath(open ? pathname : null)}>
            <Dialog.Trigger asChild>
              <button
                type="button"
                aria-label="Open navigation"
                className="flex h-10 w-10 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              >
                <Menu className="h-5 w-5" aria-hidden="true" />
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="fixed inset-0 z-50 bg-slate-950/60 lg:hidden" />
              <Dialog.Content
                aria-describedby={undefined}
                className="fixed inset-y-0 left-0 z-50 w-72 max-w-[86vw] border-r border-slate-800 bg-slate-950 shadow-2xl lg:hidden"
              >
                <Dialog.Title className="sr-only">WorkflowIQ navigation</Dialog.Title>
                <Dialog.Close asChild>
                  <button type="button" aria-label="Close navigation" className="absolute right-3 top-3 z-10 rounded-lg p-2.5 text-slate-300 hover:bg-white/10">
                    <X className="h-5 w-5" aria-hidden="true" />
                  </button>
                </Dialog.Close>
                <SidebarContent runId={runId} pathname={pathname} onNavigate={() => setOpenForPath(null)} />
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <Link href="/" className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Workflow className="h-4 w-4" aria-hidden="true" />
            </span>
            WorkflowIQ
          </Link>
        </header>

        <main className="mx-auto w-full max-w-[1480px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
