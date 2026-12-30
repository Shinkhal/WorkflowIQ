import type { Metadata } from "next";

import { ImpactView } from "@/features/analytics/impact-view";

export const metadata: Metadata = {
  title: "Impact cohorts",
};

export default function ImpactPage() {
  return <ImpactView />;
}
