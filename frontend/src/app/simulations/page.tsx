import type { Metadata } from "next";
import { FlaskConical } from "lucide-react";

import { PlannedFeature } from "@/components/planned-feature";

export const metadata: Metadata = {
  title: "Simulation & optimization (planned)",
};

export default function SimulationsPage() {
  return (
    <PlannedFeature
      eyebrow="Simulation & optimization"
      title="Scenario comparison"
      description="Planned workspace for comparing calibrated workflow simulations and constrained resource scenarios on measurable KPIs."
      icon={<FlaskConical className="h-5 w-5" aria-hidden="true" />}
      capabilities={[
        {
          title: "Calibrated baseline",
          description:
            "Traceable training-only arrival, routing and duration estimates with explicit assumptions where data is unavailable.",
        },
        {
          title: "Scenario comparison",
          description:
            "Held-out throughput, outcome mix and median/p90 TAT compared against historical distributions with uncertainty.",
        },
        {
          title: "Resource constraints",
          description:
            "Feasibility and sensitivity checks for staffing or routing scenarios, never guaranteed savings.",
        },
        {
          title: "Assumption visibility",
          description:
            "Every scenario surfaces its capacity, calendar, cost and service-time assumptions alongside KPI deltas.",
        },
      ]}
      prerequisites={[
        "Investigated lifecycle pairing and coverage for measurable service intervals.",
        "Baseline SimPy calibration with documented seeds, repetitions and censoring treatment.",
        "Explicit capacity and cost assumptions before any OR-Tools scenario optimization.",
        "Validated scenario API contract, ideally with asynchronous jobs for longer runs.",
      ]}
      boundary={
        <>
          Simulation outputs are scenario estimates for investigation, not
          guaranteed real-world cost savings or automated staffing decisions.
        </>
      }
    />
  );
}
