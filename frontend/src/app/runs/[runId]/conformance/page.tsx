import type { Metadata } from "next";

import { ConformanceView } from "@/features/analytics/conformance-view";

export const metadata: Metadata = {
  title: "Conformance",
};

export default function ConformancePage() {
  return <ConformanceView />;
}
