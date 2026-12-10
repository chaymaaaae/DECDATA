"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { Badge, StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "@/components/States";
import {
  getClaims,
  getEvidence,
  type ClaimSummary,
  type Evidence,
  type EvidenceStore,
} from "@/lib/api";
import { humanize } from "@/lib/format";

function ClauseCard({ evidence }: { evidence: Evidence }) {
  const attrs = evidence.attributes ?? {};
  const checks = attrs.checks ?? {};
  const supported = attrs.rule_supported !== false;

  return (
    <article className="card space-y-3 p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="brand">{attrs.clause_id}</Badge>
            <h3 className="text-sm font-semibold text-slate-900">{attrs.title ?? "Contract clause"}</h3>
          </div>
          <p className="mt-1 font-mono text-[11px] text-slate-400">{evidence.source_ref}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {attrs.contract_version ? <Badge tone="slate">{attrs.contract_version}</Badge> : null}
          <Badge tone={supported ? "emerald" : "amber"}>
            {supported ? "rule-backed" : "needs interpretation"}
          </Badge>
        </div>
      </div>

      <p className="text-sm leading-relaxed text-slate-700">{evidence.claim}</p>

      <div className="flex flex-wrap items-center gap-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
        <span>
          Retrieval rank:{" "}
          <span className="font-medium text-slate-700">
            {attrs.retrieval_rank ?? "—"}
          </span>
        </span>
        <span>
          BM25 score:{" "}
          <span className="font-medium text-slate-700">
            {typeof attrs.retrieval_score === "number" ? attrs.retrieval_score.toFixed(3) : "—"}
          </span>
        </span>
        <span>
          Confidence: <span className="font-medium text-slate-700">{evidence.confidence}</span>
        </span>
      </div>

      {Object.keys(checks).length > 0 ? (
        <ul className="space-y-1.5 border-t border-slate-100 pt-3">
          {Object.entries(checks).map(([name, check]) => (
            <li key={name} className="flex items-center justify-between gap-3 text-xs">
              <span className="text-slate-600">{humanize(name)}</span>
              <span className="flex items-center gap-2">
                <span className="font-mono text-[10px] text-slate-400">
                  {check.evidence_ids.join(", ")}
                </span>
                <StatusBadge
                  kind="consistency"
                  value={
                    check.status === "met"
                      ? "consistent"
                      : check.status === "not_met"
                        ? "inconsistent"
                        : "ambiguous"
                  }
                />
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </article>
  );
}

function ClausesView() {
  const params = useSearchParams();
  const initial = params.get("claim");
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [selected, setSelected] = useState<string | null>(initial);
  const [store, setStore] = useState<EvidenceStore | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getClaims()
      .then((list) => {
        setClaims(list);
        setSelected((current) => current ?? list[0]?.claim_id ?? null);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  const load = useCallback(() => {
    if (!selected) return;
    setError(null);
    setStore(null);
    getEvidence(selected)
      .then(setStore)
      .catch((err: Error) => setError(err.message));
  }, [selected]);

  useEffect(() => {
    load();
  }, [load]);

  const clauses =
    store?.evidences.filter(
      (evidence) => evidence.source_type === "contract" && evidence.attributes?.clause_id,
    ) ?? [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Contract clauses</h1>
          <p className="mt-1 text-sm text-slate-500">
            Clauses retrieved for the selected policy, with the deterministic checks that reference
            them.
          </p>
        </div>

        {claims && claims.length > 0 ? (
          <label className="text-sm">
            <span className="label mr-2">Claim</span>
            <select
              value={selected ?? ""}
              onChange={(event) => setSelected(event.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
            >
              {claims.map((claim) => (
                <option key={claim.claim_id} value={claim.claim_id}>
                  {claim.claim_id}
                </option>
              ))}
            </select>
          </label>
        ) : null}
      </div>

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {!error && (!claims || (selected && store === null)) ? (
        <Loading label="Loading clauses…" />
      ) : null}

      {store && clauses.length === 0 ? (
        <EmptyState
          title="No contract clauses"
          description="This claim has no contract evidence in its EvidenceStore."
        />
      ) : null}

      {clauses.length > 0 ? (
        <div className="grid gap-4 xl:grid-cols-2">
          {clauses.map((evidence) => (
            <ClauseCard key={evidence.evidence_id} evidence={evidence} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

export default function ClausesPage() {
  return (
    <Suspense fallback={<Loading label="Loading clauses…" />}>
      <ClausesView />
    </Suspense>
  );
}
