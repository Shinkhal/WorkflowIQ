import type { HTMLAttributes } from "react";

import { cn } from "@/lib/cn";

type BadgeTone =
  | "neutral"
  | "indigo"
  | "emerald"
  | "amber"
  | "rose"
  | "sky"
  | "slate";

const toneClasses: Record<BadgeTone, string> = {
  neutral:
    "bg-slate-100 text-slate-700 ring-slate-500/10",
  indigo:
    "bg-indigo-50 text-indigo-700 ring-indigo-600/10",
  emerald:
    "bg-emerald-50 text-emerald-700 ring-emerald-600/10",
  amber:
    "bg-amber-50 text-amber-800 ring-amber-600/10",
  rose:
    "bg-rose-50 text-rose-700 ring-rose-600/10",
  sky:
    "bg-sky-50 text-sky-700 ring-sky-600/10",
  slate:
    "bg-slate-900 text-white ring-slate-900/10",
};

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
}

export function Badge({
  tone = "neutral",
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[11px] font-semibold leading-5 ring-1 ring-inset",
        toneClasses[tone],
        className,
      )}
      {...props}
    >
      {children}
    </span>
  );
}
