import type { Metadata } from "next";
import { BrainCircuit } from "lucide-react";

import { PlannedFeature } from "@/components/planned-feature";

export const metadata: Metadata = {
  title: "Predictive monitoring (planned)",
};

export default function PredictionsPage() {
  return (
    <PlannedFeature
      eyebrow="Predictive monitoring"
      title="Next-activity & TAT prediction"
      description="Planned views for advisory next-activity predictions, remaining turnaround time and configurable SLA-risk screening."
      icon={<BrainCircuit className="h-5 w-5" aria-hidden="true" />}
      capabilities={[
        {
          title: "Next-activity prediction",
          description:
            "Label distributions from observed prefixes, evaluated with macro F1 and accuracy against a most-frequent baseline.",
        },
        {
          title: "Remaining TAT",
          description:
            "Regression estimates for completed-case targets with MAE/RMSE and prefix-length slices.",
        },
        {
          title: "SLA risk",
          description:
            "Configurable thresholds with flagged uncertainty, explicitly separated from lending decisions.",
        },
        {
          title: "Prefix cutoff transparency",
          description:
            "Inputs restricted to information available at the prediction cutoff, with open and immature cases handled explicitly.",
        },
      ]}
      prerequisites={[
        "Point-in-time prefix and target generator with tests proving no future data leakage.",
        "Chronological case-level train/validation/test splits with label maturity checks.",
        "Baseline comparison and held-out evaluation for both targets before any UI exposure.",
        "A validated prediction request/response contract; the current API is read-only analytics only.",
      ]}
      boundary={
        <>
          Predictions are advisory operational estimates for loan operations
          managers and process analysts. They must not be used for automated
          approval, rejection, pricing, fraud detection or other lending
          decisions.
        </>
      }
    />
  );
}
