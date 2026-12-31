import type { Metadata } from "next";

import { ProcessView } from "@/features/analytics/process-view";

export const metadata: Metadata = {
  title: "Process map & variants",
};

export default function ProcessPage() {
  return <ProcessView />;
}
