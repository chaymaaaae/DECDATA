import type { ReactNode } from "react";

import { humanize } from "@/lib/format";

type Tone = "emerald" | "amber" | "rose" | "brand" | "slate";

const TONES: Record<Tone, string> = {
  emerald: "border-emerald-200 bg-emerald-50 text-emerald-700",
  amber: "border-amber-200 bg-amber-50 text-amber-700",
  rose: "border-rose-200 bg-rose-50 text-rose-700",
  brand: "border-brand-100 bg-brand-50 text-brand-700",
  slate: "border-slate-200 bg-slate-50 text-slate-600",
};

const DECISION: Record<string, Tone> = {
  covered: "emerald",
  not_covered: "rose",
  undetermined: "amber",
};

const ROUTE: Record<string, Tone> = {
  automatic: "brand",
  human_review: "amber",
  fraud_review: "rose",
};

const RISK: Record<string, Tone> = {
  low: "emerald",
  medium: "amber",
  high: "rose",
  unknown: "slate",
};

const CONSISTENCY: Record<string, Tone> = {
  consistent: "emerald",
  ambiguous: "amber",
  inconsistent: "rose",
};

export function toneFor(kind: "decision" | "route" | "risk" | "consistency", value: string): Tone {
  const map =
    kind === "decision" ? DECISION : kind === "route" ? ROUTE : kind === "risk" ? RISK : CONSISTENCY;
  return map[value] ?? "slate";
}

export function Badge({ tone = "slate", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`chip ${TONES[tone]}`}>{children}</span>;
}

export function StatusBadge({
  kind,
  value,
}: {
  kind: "decision" | "route" | "risk" | "consistency";
  value: string;
}) {
  return <Badge tone={toneFor(kind, value)}>{humanize(value)}</Badge>;
}
