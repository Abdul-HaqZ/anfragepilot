import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AnfragePilot — German enquiry-to-CRM agent",
  description:
    "Extracts German customer enquiries, drafts Sie/du-correct replies with commitment guardrails, and writes to the CRM only after human approval via MCP tools.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="bg-slate-50 text-slate-900 antialiased">{children}</body>
    </html>
  );
}
