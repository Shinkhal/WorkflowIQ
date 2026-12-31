import type { Metadata } from "next";
import { FolderSearch } from "lucide-react";

import { PlannedFeature } from "@/components/planned-feature";

export const metadata: Metadata = {
  title: "Loan case explorer (planned)",
};

export default function LoansPage() {
  return (
    <PlannedFeature
      eyebrow="Loan operations UI"
      title="Loan case explorer"
      description="Planned operational workspace for exploring loan applications, turnaround time, bottlenecks and simulated improvements."
      icon={<FolderSearch className="h-5 w-5" aria-hidden="true" />}
      capabilities={[
        {
          title: "Restricted case views",
          description:
            "Role-based exploration of individual loan case timelines with audit logging and disclosure controls.",
        },
        {
          title: "Case TAT context",
          description:
            "Observed activity history, elapsed gaps and retrospective outcome context presented with explicit metric definitions.",
        },
        {
          title: "Prediction integration",
          description:
            "Next-activity, remaining-TAT and configurable SLA-risk views once the prediction interface is validated.",
        },
        {
          title: "Scenario links",
          description:
            "Compare operational findings with simulation scenarios and resource constraints without automating staffing decisions.",
        },
      ]}
      prerequisites={[
        "Authenticated individual identity and role-based authorization, not a shared internal token.",
        "Agreed disclosure rules and small-cohort protections for restricted case-level data.",
        "Validated case detail and timeline API contracts separate from aggregate report endpoints.",
        "Integration review with AIML metric owners for definitions and limitation copy.",
      ]}
      boundary={
        <>
          WorkflowIQ does not score creditworthiness, approve or reject loans,
          detect financial fraud, manage repayments or replace core banking
          systems. Individual case records are not exposed by the current
          report-backed API.
        </>
      }
    />
  );
}
