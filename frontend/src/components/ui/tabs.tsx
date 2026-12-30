"use client";

import * as TabsPrimitive from "@radix-ui/react-tabs";
import type { ReactNode } from "react";

export function Tabs<T extends string>({
  tabs,
  value,
  onChange,
  ariaLabel,
  children,
}: {
  tabs: ReadonlyArray<{ id: T; label: string }>;
  value: T;
  onChange: (value: T) => void;
  ariaLabel: string;
  children: ReactNode;
}) {
  return (
    <TabsPrimitive.Root
      value={value}
      onValueChange={(next) => {
        const tab = tabs.find(({ id }) => id === next);
        if (tab) onChange(tab.id);
      }}
      activationMode="manual"
    >
      <TabsPrimitive.List
        aria-label={ariaLabel}
        className="scrollbar-thin flex gap-1 overflow-x-auto rounded-xl bg-slate-100 p-1"
      >
        {tabs.map((tab) => (
          <TabsPrimitive.Trigger
            key={tab.id}
            value={tab.id}
            className="shrink-0 rounded-lg px-3 py-2 text-xs font-semibold text-slate-600 hover:text-slate-950 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-indigo-600 data-[state=active]:bg-white data-[state=active]:text-slate-950 data-[state=active]:shadow-sm"
          >
            {tab.label}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {tabs.map((tab) => (
        <TabsPrimitive.Content key={tab.id} value={tab.id} className="mt-4">
          {value === tab.id && children}
        </TabsPrimitive.Content>
      ))}
    </TabsPrimitive.Root>
  );
}
