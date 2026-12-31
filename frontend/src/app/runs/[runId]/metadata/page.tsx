import type { Metadata } from "next";

import { MetadataView } from "@/features/analytics/metadata-view";

export const metadata: Metadata = {
  title: "Report metadata",
};

export default function MetadataPage() {
  return <MetadataView />;
}
