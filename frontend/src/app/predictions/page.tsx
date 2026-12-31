import type { Metadata } from "next";

import { PredictionsView } from "@/features/predictions/predictions-view";

export const metadata: Metadata = { title: "Predictive monitoring" };

export default function PredictionsPage() {
  return <PredictionsView />;
}
