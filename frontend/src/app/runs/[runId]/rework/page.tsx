import type { Metadata } from "next";

import { ReworkView } from "@/features/analytics/rework-view";

export const metadata: Metadata = {
  title: "Rework & repeats",
};

export default function ReworkPage() {
  return <ReworkView />;
}
