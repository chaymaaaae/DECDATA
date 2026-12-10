"use client";

import { useCallback, useState } from "react";

import type { ClaimDetail } from "@/lib/api";
import { formatDate, formatEuro, humanize } from "@/lib/format";
import { DecisionPanel } from "./DecisionPanel";
import { EvidenceTimeline } from "./EvidenceTimeline";
import { Badge, StatusBadge } from "./StatusBadge";
import { EmptyState } from "./States";

export function ClaimReport({ data }: { data: ClaimDetail }) {
  const [activeId, setActiveId] = useState<string | null>(null);

  const highlight = useCallback((id: string) => {
    setActiveId(id);
    const target = document.getElementById(`evidence-${id}`);
    target?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, []);

  const { claim, evidence_store: store, decision } = data;

  return (
    <div className="space-y-6">
      <section className="card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="font-mono text-xs text-slate-400">{claim.claim_id}</p>
            <h1 className="mt-1 text-xl font-semibold text-slate-900">
              {humanize(claim.incident_type)} claim
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-slate-500">
              {claim.description ?? "No incident description provided."}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge kind="consistency" value={store.consistency.status} />
            <StatusBadge kind="risk" value={claim.fraud_risk} />
          </div>
        </div>

        <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-slate-100 pt-4 text-sm sm:grid-cols-4">
          <div>
            <dt className="label">Policy</dt>
            <dd className="mt-0.5 font-mono text-xs text-slate-700">{claim.policy_id ?? "—"}</dd>
          </div>
          <div>
            <dt className="label">Incident date</dt>
            <dd className="mt-0.5 text-slate-700">{formatDate(claim.incident_date)}</dd>
          </div>
          <div>
            <dt className="label">Declared amount</dt>
            <dd className="mt-0.5 text-slate-700">{formatEuro(claim.estimated_amount_eur)}</dd>
          </div>
          <div>
            <dt className="label">Evidence items</dt>
            <dd className="mt-0.5 text-slate-700">{store.evidences.length}</dd>
          </div>
        </dl>

        {claim.attachments.length > 0 ? (
          <div className="mt-4 border-t border-slate-100 pt-4">
            <p className="label">Submitted attachments</p>
            <ul className="mt-2 flex flex-wrap gap-2">
              {claim.attachments.map((attachment) => (
                <li
                  key={attachment.path}
                  className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5"
                >
                  <span className="font-mono text-[11px] text-slate-600">{attachment.path}</span>
                  {attachment.type ? (
                    <Badge tone="slate">{humanize(attachment.type)}</Badge>
                  ) : null}
                  <Badge tone={attachment.exists ? "emerald" : "rose"}>
                    {attachment.exists ? "present" : "missing"}
                  </Badge>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div>
          <h2 className="mb-3 text-sm font-semibold text-slate-700">Evidence store</h2>
          {store.evidences.length > 0 ? (
            <EvidenceTimeline
              evidences={store.evidences}
              activeId={activeId}
              onSelect={highlight}
            />
          ) : (
            <EmptyState
              title="No evidence extracted"
              description="The pipeline did not produce any evidence for this claim."
            />
          )}
        </div>

        <div>
          <h2 className="mb-3 text-sm font-semibold text-slate-700">Decision</h2>
          <DecisionPanel
            decision={decision}
            activeId={activeId}
            onCitationClick={highlight}
          />
        </div>
      </div>
    </div>
  );
}
