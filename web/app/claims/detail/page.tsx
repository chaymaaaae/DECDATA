"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";

import { ClaimReport } from "@/components/ClaimReport";
import { EmptyState, ErrorState, Loading } from "@/components/States";
import { getClaim, type ClaimDetail } from "@/lib/api";

function ClaimDetailView() {
  const params = useSearchParams();
  const claimId = params.get("id");
  const [data, setData] = useState<ClaimDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    if (!claimId) return;
    setError(null);
    setData(null);
    getClaim(claimId)
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, [claimId]);

  useEffect(() => {
    load();
  }, [load]);

  if (!claimId) {
    return (
      <EmptyState
        title="No claim selected"
        description="Open a claim from the claims overview to see its evidence and decision."
      >
        <Link href="/" className="btn-primary">
          Back to claims
        </Link>
      </EmptyState>
    );
  }

  return (
    <div className="space-y-6">
      <nav className="text-sm text-slate-500">
        <Link href="/" className="hover:text-brand-700">
          Claims
        </Link>
        <span className="mx-2 text-slate-300">/</span>
        <span className="font-mono text-slate-700">{claimId}</span>
      </nav>

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {!error && data === null ? <Loading label="Running the claim pipeline…" /> : null}
      {data ? <ClaimReport data={data} /> : null}
    </div>
  );
}

export default function ClaimDetailPage() {
  return (
    <Suspense fallback={<Loading label="Loading claim…" />}>
      <ClaimDetailView />
    </Suspense>
  );
}
