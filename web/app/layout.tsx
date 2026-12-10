import type { Metadata } from "next";
import type { ReactNode } from "react";

import { Nav } from "@/components/Nav";
import "./globals.css";

export const metadata: Metadata = {
  title: "VeriClaim — Claims intelligence",
  description:
    "Traceable automobile claim decisions, explained fraud-risk scoring, and human review routing.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <Nav />
        <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">{children}</main>
        <footer className="mx-auto max-w-7xl px-4 pb-10 text-xs text-slate-400 sm:px-6 lg:px-8">
          VeriClaim prototype · decisions are traceable to an EvidenceStore and cited clauses.
        </footer>
      </body>
    </html>
  );
}
