import type { HTMLAttributes, ReactNode, TdHTMLAttributes, ThHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

type Align = "left" | "right" | "center";

const alignClasses: Record<Align, string> = {
  left: "text-left",
  right: "text-right",
  center: "text-center",
};

interface TableProps extends HTMLAttributes<HTMLTableElement> {
  minWidthClassName?: string;
}

export function Table({
  className,
  minWidthClassName = "min-w-[720px]",
  ...props
}: TableProps) {
  return (
    <div className="scrollbar-thin w-full overflow-x-auto">
      <table
        className={cn(
          "w-full border-collapse text-left text-sm",
          minWidthClassName,
          className,
        )}
        {...props}
      />
    </div>
  );
}

export function THead({ children }: { children: ReactNode }) {
  return (
    <thead className="border-b border-slate-200 bg-slate-50/80">
      {children}
    </thead>
  );
}

export function TBody({ children }: { children: ReactNode }) {
  return <tbody className="divide-y divide-slate-100">{children}</tbody>;
}

interface ThProps extends ThHTMLAttributes<HTMLTableCellElement> {
  align?: Align;
}

export function Th({
  align = "left",
  className,
  children,
  ...props
}: ThProps) {
  return (
    <th
      scope="col"
      className={cn(
        "whitespace-nowrap px-4 py-3 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-500",
        alignClasses[align],
        className,
      )}
      {...props}
    >
      {children}
    </th>
  );
}

interface TdProps extends TdHTMLAttributes<HTMLTableCellElement> {
  align?: Align;
  numeric?: boolean;
}

export function Td({
  align = "left",
  numeric = false,
  className,
  children,
  ...props
}: TdProps) {
  return (
    <td
      className={cn(
        "px-4 py-3 align-middle text-slate-700",
        alignClasses[align],
        numeric && "tabular-nums",
        className,
      )}
      {...props}
    >
      {children}
    </td>
  );
}
