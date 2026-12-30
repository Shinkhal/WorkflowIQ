import type { Metadata } from "next";

import { RunsHome } from "@/components/landing/runs-home";

export const metadata: Metadata = {
  title: { absolute: "WorkflowIQ · Loan operations analytics" },
};

export default function HomePage() {
  return <RunsHome />;
}
