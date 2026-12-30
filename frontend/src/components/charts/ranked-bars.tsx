"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ChevronDown } from "lucide-react";

export interface RankedBarItem {
  label: string;
  value: number;
  displayValue: string;
  sublabel?: string;
}

const barColors = {
  indigo: "var(--color-indigo-600)",
  emerald: "var(--color-emerald-600)",
  sky: "var(--color-sky-600)",
  amber: "var(--color-amber-600)",
  rose: "var(--color-rose-600)",
  slate: "var(--color-slate-600)",
} as const;

export type BarColor = keyof typeof barColors;

export function RankedBars({
  items,
  color = "indigo",
  emptyLabel = "No supported rows available.",
  maxValue,
  unit,
}: {
  items: RankedBarItem[];
  color?: BarColor;
  emptyLabel?: string;
  maxValue?: number;
  unit?: "%" | "h" | "d";
}) {
  if (!items.length) {
    return <p className="py-6 text-center text-sm text-slate-600">{emptyLabel}</p>;
  }

  return (
    <div className="min-w-0 space-y-2">
      <div style={{ height: Math.max(130, items.length * 38 + 32) }}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <BarChart data={items} layout="vertical" margin={{ right: 14 }} accessibilityLayer>
            <CartesianGrid horizontal={false} stroke="var(--color-slate-200)" />
            <XAxis
              type="number"
              domain={[0, maxValue ?? "auto"]}
              tick={{ fontSize: 11 }}
              tickFormatter={(value: number) => `${value}${unit ?? ""}`}
            />
            <YAxis
              type="category"
              dataKey="label"
              width={112}
              tickLine={false}
              axisLine={false}
              tick={{ fontSize: 11 }}
              tickFormatter={(name: string) => name.length > 14 ? `${name.slice(0, 13)}…` : name}
            />
            <Tooltip
              cursor={{ fill: "var(--color-slate-100)" }}
              content={({ active, payload }) => {
                const row = payload?.[0]?.payload as RankedBarItem | undefined;
                if (!active || !row) return null;
                return (
                  <div className="max-w-56 rounded-lg border border-slate-200 bg-white p-2.5 text-xs shadow-md">
                    <p className="font-semibold text-slate-900">{row.label}</p>
                    <p className="mt-1 text-slate-700">{row.displayValue}</p>
                    {row.sublabel && <p className="mt-1 text-slate-600">{row.sublabel}</p>}
                  </div>
                );
              }}
            />
            <Bar dataKey="value" fill={barColors[color]} radius={[0, 4, 4, 0]} maxBarSize={20} isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="rounded-lg border border-slate-200 text-sm">
        <summary className="flex cursor-pointer items-center justify-between px-3 py-2 font-medium text-slate-700">
          Chart values <ChevronDown aria-hidden="true" className="size-4" />
        </summary>
        <ol className="divide-y divide-slate-100 border-t border-slate-200 px-3">
          {items.map((row, index) => (
            <li key={`${row.label}-${index}`} className="py-2">
              <div className="flex flex-wrap justify-between gap-x-4 gap-y-1">
                <span className="font-medium text-slate-800">{row.label}</span>
                <span className="tabular-nums text-slate-700">{row.displayValue}</span>
              </div>
              {row.sublabel && <p className="mt-1 text-xs text-slate-600">{row.sublabel}</p>}
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
