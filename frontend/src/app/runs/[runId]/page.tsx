import type { Metadata } from "next";

import { OverviewView } from "@/features/analytics/overview-view";

export const metadata: Metadata = {
  title: "Run overview",
};

export default function RunOverviewPage() {
  return <OverviewView />;
}
