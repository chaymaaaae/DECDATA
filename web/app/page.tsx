"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ClaimCard } from "@/components/ClaimCard";
import { EmptyState, ErrorState, Loading } from "@/components/States";
import { getClaims, type ClaimSummary } from "@/lib/api";
import { formatPercent } from "@/lib/format";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="card p-4">
      <p className="label">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
      {hint ? <p className="mt-0.5 text-xs text-slate-400">{hint}</p> : null}
    </div>
  );
}

export default function ClaimsPage() {
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    setClaims(null);
    getClaims()
      .then(setClaims)
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const automatic = claims?.filter((claim) => claim.route === "automatic").length ?? 0;
  const human = claims?.filter((claim) => claim.route === "human_review").length ?? 0;
  const fraud = claims?.filter((claim) => claim.route === "fraud_review").length ?? 0;
  const averageScore =
    claims && claims.length > 0
      ? claims.reduce((total, claim) => total + claim.fraud_score, 0) / claims.length
      : 0;

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="eyebrow">VeriClaim · AXA Morocco hackathon</div>
          <h1 className="page-title">Claims, made clearer.</h1>
          <p className="lede">
            Traceable coverage decisions, fraud-risk scoring, and review routing for synthetic
            automobile claims.
          </p>
        </div>
        <Link href="/submit/" className="btn-primary">
          Start a claim
        </Link>
      </div>

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {!error && claims === null ? <Loading label="Loading claims…" /> : null}

      {claims ? (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <Stat label="Total claims" value={String(claims.length)} />
            <Stat label="Automatic" value={String(automatic)} hint="straight-through" />
            <Stat label="Human review" value={String(human)} hint="needs a reviewer" />
            <Stat
              label="Fraud review"
              value={String(fraud)}
              hint={`avg score ${formatPercent(averageScore)}`}
            />
          </div>

          {claims.length === 0 ? (
            <EmptyState
              title="No claims available"
              description="The API returned an empty claim list."
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              {claims.map((claim) => (
                <ClaimCard key={claim.claim_id} claim={claim} />
              ))}
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}
