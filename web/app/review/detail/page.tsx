"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { ClaimReport } from "@/components/ClaimReport";
import { ErrorState, Loading } from "@/components/States";
import { Badge, StatusBadge } from "@/components/StatusBadge";
import { explainReviewCase, getReviewCase, type ReviewCase } from "@/lib/api";
import { humanize } from "@/lib/format";

function ReviewDetailView() {
  const params = useSearchParams();
  const caseId = params.get("id");
  const [reviewCase, setReviewCase] = useState<ReviewCase | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => {
    if (!caseId) return;
    setError(null);
    getReviewCase(caseId).then(setReviewCase).catch((err: Error) => setError(err.message));
  }, [caseId]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!reviewCase || reviewCase.grok_explanation) return;
    explainReviewCase(reviewCase.case_id).then(setReviewCase).catch(() => {
      // The structured review remains usable when the optional provider is unavailable.
    });
  }, [reviewCase]);

  if (!caseId) return <ErrorState message="No review case selected." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!reviewCase) return <Loading label="Loading human-review case…" />;

  const explanation = reviewCase.grok_explanation;
  const report = {
    claim: {
      ...reviewCase.decision,
      claim_id: reviewCase.claim.claim_id,
      policy_id: reviewCase.claim.policy_id,
      incident_date: reviewCase.claim.incident.date,
      incident_type: reviewCase.claim.incident.type,
      description: reviewCase.claim.incident.description,
      estimated_amount_eur: reviewCase.claim.estimated_amount_eur ?? null,
      attachments: reviewCase.documents.map((document) => ({ path: document.filename, type: "document", category: document.category, exists: true })),
    },
    evidence_store: reviewCase.evidence_store,
    decision: reviewCase.decision,
  };

  return <div className="space-y-6"><Link href="/review/" className="text-sm font-semibold text-brand-700 hover:underline">← Back to review queue</Link><div className="flex flex-wrap items-end justify-between gap-4"><div><div className="eyebrow">Human review case</div><h1 className="page-title">{reviewCase.claim.claim_id}</h1><p className="lede">Review the original uploads and the structured evidence before making a coverage decision.</p></div><div className="flex flex-wrap gap-2"><StatusBadge kind="route" value={reviewCase.decision.route} /><StatusBadge kind="decision" value={reviewCase.decision.decision} /></div></div><section className="card p-5"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="section-title">Reviewer brief</h2><p className="mt-1 text-sm text-slate-500">The generated explanation is advisory only. The structured evidence and contract citations remain the source of truth.</p></div></div>{explanation?.available ? <div className="mt-4 grid gap-4 md:grid-cols-3"><div className="rounded-xl bg-brand-50 p-4 md:col-span-1"><p className="label">Summary</p><p className="mt-2 text-sm leading-6 text-slate-700">{explanation.summary}</p></div><div className="rounded-xl bg-amber-50 p-4"><p className="label">Why review</p><ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-700">{(explanation.why_review ?? []).map((item) => <li key={item}>{item}</li>)}</ul></div><div className="rounded-xl bg-slate-50 p-4"><p className="label">Reviewer checklist</p><ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-slate-700">{(explanation.reviewer_checklist ?? []).map((item) => <li key={item}>{item}</li>)}</ul></div></div> : <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">{explanation?.message ?? "Preparing the structured review…"}</div>}</section><section className="card p-5"><div className="flex items-center justify-between gap-3"><div><h2 className="section-title">Submitted documents</h2><p className="mt-1 text-sm text-slate-500">Open the original local copies alongside the EvidenceStore below.</p></div><Badge tone="brand">{reviewCase.documents.length} documents</Badge></div><div className="mt-4 grid gap-4 md:grid-cols-2">{reviewCase.documents.map((document) => <div key={document.document_id} className="rounded-xl border border-slate-200 p-4"><div className="flex items-start justify-between gap-3"><div><p className="font-medium text-slate-800">{document.filename}</p><p className="mt-1 text-xs text-slate-500">{humanize(document.category)}</p></div><a href={document.url} target="_blank" rel="noreferrer" className="btn-secondary text-xs">Open</a></div>{document.category === "damage_photo" ? <img src={document.url} alt={`Uploaded ${document.filename}`} className="mt-3 max-h-72 w-full rounded-lg object-contain bg-slate-100" /> : <p className="mt-3 text-xs text-slate-500">Document preserved locally. Open it to inspect the original file.</p>}<p className="mt-3 break-all font-mono text-[10px] text-slate-400">{document.evidence_ids.join(", ") || "No evidence extracted"}</p></div>)}</div></section><ClaimReport data={report} /></div>;
}

export default function ReviewDetailPage() {
  return <Suspense fallback={<Loading label="Loading review case…" />}><ReviewDetailView /></Suspense>;
}
