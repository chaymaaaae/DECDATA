"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ErrorState, EmptyState, Loading } from "@/components/States";
import { StatusBadge } from "@/components/StatusBadge";
import { getReviewCases, type ReviewCaseSummary } from "@/lib/api";
import { formatDate, humanize } from "@/lib/format";

export default function ReviewQueuePage() {
  const [cases, setCases] = useState<ReviewCaseSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => {
    setError(null);
    getReviewCases().then(setCases).catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => { load(); }, [load]);

  return <div className="space-y-8"><div className="max-w-3xl"><div className="eyebrow">Human review queue</div><h1 className="page-title">Cases that need a second look.</h1><p className="lede">These cases were not silently forced into an automatic decision. Open one to review the uploaded documents, evidence, explanations, and next steps.</p></div>{error ? <ErrorState message={error} onRetry={load} /> : null}{!error && cases === null ? <Loading label="Loading review cases…" /> : null}{cases?.length === 0 ? <EmptyState title="No human-review cases" description="Cases routed for human review will appear here after confirmation." /> : null}{cases && cases.length > 0 ? <div className="grid gap-4 lg:grid-cols-2">{cases.map((reviewCase) => <Link key={reviewCase.case_id} href={`/review/detail?id=${encodeURIComponent(reviewCase.case_id)}`} className="card group p-5 transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-md"><div className="flex items-start justify-between gap-3"><div><p className="font-mono text-xs text-slate-400">{reviewCase.case_id}</p><h2 className="mt-1 text-lg font-semibold text-slate-900">{reviewCase.claim_id}</h2><p className="mt-1 text-xs text-slate-500">Created {formatDate(reviewCase.created_at)}</p></div><StatusBadge kind="route" value={reviewCase.route} /></div><div className="mt-4 flex flex-wrap gap-2"><StatusBadge kind="decision" value={reviewCase.decision} /><StatusBadge kind="risk" value={reviewCase.fraud_risk} /></div><dl className="mt-4 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 text-sm"><div><dt className="label">Documents</dt><dd className="mt-1 text-slate-700">{reviewCase.document_count}</dd></div><div><dt className="label">Explanation</dt><dd className="mt-1 text-slate-700">{reviewCase.grok_available ? "Explanation ready" : "Structured review"}</dd></div></dl><p className="mt-4 text-sm font-semibold text-brand-700 group-hover:text-brand-800">Open review case →</p></Link>)}</div> : null}</div>;
}
