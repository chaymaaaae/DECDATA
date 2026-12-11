"use client";

import { useCallback, useEffect, useState } from "react";

import { explainClaim, type ClaimDetail, type GrokExplanation, type IssueDetail } from "@/lib/api";
import { formatDate, formatEuro, humanize } from "@/lib/format";
import { DecisionPanel } from "./DecisionPanel";
import { EvidenceTimeline } from "./EvidenceTimeline";
import { Badge, StatusBadge } from "./StatusBadge";
import { EmptyState } from "./States";

function friendlyIssue(issue: IssueDetail): string {
  const detail = issue.detail;
  if (issue.code === "estimate_predates_incident") {
    const match = detail.match(/Estimate date ([0-9-]+) precedes incident date ([0-9-]+)/);
    return match ? `The repair estimate date (${match[1]}) is earlier than the reported incident date (${match[2]}).` : "The repair estimate date is earlier than the reported incident date.";
  }
  if (issue.code === "repair_amount_discrepancy") {
    const match = detail.match(/Declared ([0-9.]+) EUR differs from the documented ([0-9.]+) EUR/);
    return match ? `The declared repair amount (€${match[1]}) differs from the documented estimate (€${match[2]}).` : "The declared repair amount differs from the documented estimate.";
  }
  if (issue.code === "consistency_mismatch") return "A form value differs from the value extracted from an uploaded document. Both values remain available for review.";
  if (issue.code === "needs_human_review" && detail.includes("policy")) return "The submitted policy ID could not be matched to the available policy records. A reviewer must verify the policy document and coverage terms.";
  if (issue.code === "extraction_failed") return "A submitted document could not be fully processed. A reviewer should inspect the original file.";
  return detail.replace(/\s*\([^)]*(?:draft:|ev-|#page=|#document)[^)]*\)/g, "").trim();
}

export function ClaimReport({ data, grokExplanation, enableGrok = true }: { data: ClaimDetail; grokExplanation?: GrokExplanation | null; enableGrok?: boolean }) {
  const [activeId, setActiveId] = useState<string | null>(null);
  const [grok, setGrok] = useState<GrokExplanation | null>(grokExplanation ?? null);
  const [grokLoading, setGrokLoading] = useState(enableGrok && !grokExplanation);
  useEffect(() => {
    if (!enableGrok || grokExplanation || !data.claim.claim_id) return;
    let active = true;
    setGrokLoading(true);
    explainClaim(data.claim.claim_id).then((value) => { if (active) setGrok(value); }).catch(() => { if (active) setGrok({ available: false, message: "The optional explanation service is unavailable." }); }).finally(() => { if (active) setGrokLoading(false); });
    return () => { active = false; };
  }, [data.claim.claim_id, enableGrok, grokExplanation]);

  const highlight = useCallback((id: string) => {
    setActiveId(id);
    const target = document.getElementById(`evidence-${id}`);
    target?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, []);

  const { claim, evidence_store: store, decision } = data;
  const consistencyIssues = decision.issues.filter(
    (issue) => issue.code === "consistency_mismatch" || issue.kind === "consistency",
  );
  const consistencyMessages = Array.from(
    new Set([...store.consistency.issues.map((detail) => friendlyIssue({ code: "consistency_mismatch", source: "document", detail })), ...consistencyIssues.map(friendlyIssue)]),
  );
  const friendlyIssues = decision.issues.map((issue) => ({ ...issue, detail: friendlyIssue(issue) }));
  const fallbackExplanation = decision.needs_human_review ? "The evidence does not support a final automatic coverage decision. Review the highlighted inconsistencies, document quality, and cited policy terms." : decision.explanation;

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
                  {attachment.category ? <Badge tone="brand">{humanize(attachment.category)}</Badge> : null}
                  <Badge tone={attachment.exists ? "emerald" : "rose"}>
                    {attachment.exists ? "available" : "missing"}
                  </Badge>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </section>

      {grokLoading || grok?.available ? <section className="card border-brand-100 bg-brand-50/60 p-5"><div className="flex items-center justify-between gap-3"><p className="label">Generated explanation</p></div>{grokLoading ? <p className="mt-2 text-sm text-slate-600">Preparing a plain-language explanation…</p> : <p className="mt-2 text-sm leading-6 text-slate-700">{grok?.summary}</p>}<p className="mt-3 text-xs text-slate-500">This summary is advisory. The structured evidence, decision rules, and human review remain authoritative.</p></section> : null}

      <section className={`card p-5 ${store.consistency.status === "consistent" ? "border-emerald-200 bg-emerald-50/50" : "border-amber-200 bg-amber-50/60"}`}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Consistency analysis</h2>
            <p className="mt-1 text-sm text-slate-600">Cross-source checks compare the form, documents, image observations, and policy evidence.</p>
          </div>
          <StatusBadge kind="consistency" value={store.consistency.status} />
        </div>
        {consistencyMessages.length > 0 ? <ul className="mt-4 space-y-2">{consistencyMessages.map((message, index) => <li key={`${message}-${index}`} className="rounded-lg border border-white/80 bg-white/70 px-3 py-2 text-sm text-slate-700">{message}</li>)}</ul> : <p className="mt-4 text-sm text-emerald-800">No consistency issues were reported for this claim.</p>}
        {consistencyIssues.length > 0 ? <p className="mt-3 text-xs font-medium text-amber-800">Conflicting values remain separate in the EvidenceStore and require human review.</p> : null}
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
            displayExplanation={grok?.available && grok.summary ? grok.summary : fallbackExplanation}
            displayIssues={friendlyIssues}
          />
        </div>
      </div>
    </div>
  );
}
