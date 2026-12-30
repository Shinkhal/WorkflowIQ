import type { Metadata } from "next";

import { BottlenecksView } from "@/features/analytics/bottlenecks-view";

export const metadata: Metadata = {
  title: "Bottleneck candidates",
};

export default function BottlenecksPage() {
  return <BottlenecksView />;
}
