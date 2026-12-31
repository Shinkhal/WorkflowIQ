import type { Metadata } from "next";
import type { ReactNode } from "react";

import { AppShell } from "@/components/app-shell";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "WorkflowIQ · Loan operations analytics",
    template: "%s · WorkflowIQ",
  },
  description:
    "Internal loan operations dashboard for WorkflowIQ process-mining reports, conformance diagnostics and operational investigation.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
