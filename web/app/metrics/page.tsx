"use client";

import { useCallback, useEffect, useState } from "react";

import { Badge, StatusBadge } from "@/components/StatusBadge";
import { EmptyState, ErrorState, Loading } from "@/components/States";
import {
  getClaims,
  getDecision,
  getReference,
  type ClaimMetrics,
  type ClaimSummary,
  type Decision,
  type ReferenceResponse,
} from "@/lib/api";
import { formatNumber, formatPercent, humanize } from "@/lib/format";

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg bg-slate-50 p-3">
      <p className="label">{label}</p>
      <p className="mt-1 text-xl font-semibold text-slate-900">{value}</p>
      {hint ? <p className="mt-0.5 text-[11px] text-slate-400">{hint}</p> : null}
    </div>
  );
}

function MetricsSection({ title, metrics }: { title: string; metrics: ClaimMetrics }) {
  return (
    <section className="card space-y-4 p-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
        <Badge tone="slate">{metrics.cases} cases</Badge>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Metric
          label="Coverage"
          value={`${metrics.coverage_correct}/${metrics.cases}`}
          hint="correct decisions"
        />
        <Metric
          label="Routing"
          value={`${metrics.routing_correct}/${metrics.cases}`}
          hint="correct routes"
        />
        <Metric
          label="Clauses"
          value={`${metrics.required_clauses_correct}/${metrics.cases}`}
          hint="required clauses present"
        />
        <Metric
          label="Review rate"
          value={formatPercent(metrics.review_rate)}
          hint="sent to a human"
        />
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div>
          <p className="label">Routing precision</p>
          <ul className="mt-2 space-y-1.5 text-sm">
            {Object.entries(metrics.routing_precision).map(([route, value]) => (
              <li key={route} className="flex items-center justify-between">
                <StatusBadge kind="route" value={route} />
                <span className="font-medium text-slate-700">{formatPercent(value)}</span>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <p className="label">Fraud review ({formatPercent(metrics.fraud_review.threshold)} threshold)</p>
          <dl className="mt-2 grid grid-cols-4 gap-2 text-center text-xs">
            {(
              [
                ["TP", metrics.fraud_review.tp],
                ["FP", metrics.fraud_review.fp],
                ["FN", metrics.fraud_review.fn],
                ["TN", metrics.fraud_review.tn],
              ] as const
            ).map(([key, value]) => (
              <div key={key} className="rounded-md border border-slate-200 py-1.5">
                <dt className="text-[10px] uppercase text-slate-400">{key}</dt>
                <dd className="text-sm font-semibold text-slate-700">{value}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-2 text-xs text-slate-500">
            Precision {formatPercent(metrics.fraud_review.precision)} · Recall{" "}
            {formatPercent(metrics.fraud_review.recall)} · F1{" "}
            {formatPercent(metrics.fraud_review.f1)}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap gap-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
        <span>
          Mean latency:{" "}
          <span className="font-medium text-slate-700">
            {formatNumber(metrics.latency_ms.mean, 2)} ms
          </span>
        </span>
        <span>
          p95 latency:{" "}
          <span className="font-medium text-slate-700">
            {formatNumber(metrics.latency_ms.p95_nearest_rank, 2)} ms
          </span>
        </span>
        {metrics.reference_extraction ? (
          <span>
            Reference extraction:{" "}
            <span className="font-medium text-slate-700">
              {metrics.reference_extraction.exact_matches}/{metrics.reference_extraction.reference_fields}
            </span>
          </span>
        ) : null}
      </div>
    </section>
  );
}

function Match({ ok }: { ok: boolean }) {
  return <Badge tone={ok ? "emerald" : "rose"}>{ok ? "match" : "mismatch"}</Badge>;
}

export default function MetricsPage() {
  const [reference, setReference] = useState<ReferenceResponse | null>(null);
  const [claims, setClaims] = useState<ClaimSummary[] | null>(null);
  const [decisions, setDecisions] = useState<Record<string, Decision>>({});
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    setReference(null);
    setClaims(null);
    setDecisions({});
    Promise.all([getReference(), getClaims()])
      .then(async ([referenceData, claimData]) => {
        const ids = referenceData.expected.map((item) => item.claim_id);
        const entries = await Promise.all(
          ids.map(async (id) => [id, await getDecision(id)] as const),
        );
        setReference(referenceData);
        setClaims(claimData);
        setDecisions(Object.fromEntries(entries));
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const metrics = reference?.metrics;
  const byId = new Map((claims ?? []).map((claim) => [claim.claim_id, claim]));

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Evaluation metrics</h1>
        <p className="mt-1 text-sm text-slate-500">
          Claim-level results, fraud-review performance, and traceability checks produced by the
          evaluation scripts.
        </p>
      </div>

      {error ? <ErrorState message={error} onRetry={load} /> : null}
      {!error && reference === null ? <Loading label="Loading metrics…" /> : null}

      {reference ? (
        <>
          {metrics?.development ? (
            <MetricsSection title="Supplied development cases" metrics={metrics.development} />
          ) : null}
          {metrics?.held_out_synthetic ? (
            <MetricsSection
              title="Separate held-out synthetic suite"
              metrics={metrics.held_out_synthetic}
            />
          ) : null}

          {!metrics?.development && !metrics?.held_out_synthetic ? (
            <EmptyState
              title="No claim metrics available"
              description="Run evaluation/evaluate_claims.py to generate results/claim-metrics.json."
            />
          ) : null}

          <section className="card p-5">
            <h2 className="text-sm font-semibold text-slate-900">Expected vs. actual</h2>
            <p className="mt-1 text-xs text-slate-500">
              Expected labels are shown for demo comparison only; the decision engine never reads
              them.
            </p>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-400">
                    <th className="py-2 pr-4 font-medium">Claim</th>
                    <th className="py-2 pr-4 font-medium">Expected decision</th>
                    <th className="py-2 pr-4 font-medium">Actual</th>
                    <th className="py-2 pr-4 font-medium">Coverage</th>
                    <th className="py-2 pr-4 font-medium">Route</th>
                    <th className="py-2 pr-4 font-medium">Risk</th>
                    <th className="py-2 pr-4 font-medium">Clauses</th>
                  </tr>
                </thead>
                <tbody>
                  {reference.expected.map((expected) => {
                    const actual = byId.get(expected.claim_id);
                    const decision = decisions[expected.claim_id];
                    const actualClauses = new Set(decision?.clause_ids ?? []);
                    const clausesOk = expected.required_citations.every((clause) =>
                      actualClauses.has(clause),
                    );
                    return (
                      <tr key={expected.claim_id} className="border-b border-slate-100">
                        <td className="py-2.5 pr-4 font-mono text-xs text-slate-600">
                          {expected.claim_id}
                        </td>
                        <td className="py-2.5 pr-4">
                          <StatusBadge kind="decision" value={expected.coverage_decision} />
                        </td>
                        <td className="py-2.5 pr-4">
                          {actual ? (
                            <StatusBadge kind="decision" value={actual.decision} />
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="py-2.5 pr-4">
                          <Match ok={actual?.decision === expected.coverage_decision} />
                        </td>
                        <td className="py-2.5 pr-4">
                          <Match ok={actual?.route === expected.route} />
                        </td>
                        <td className="py-2.5 pr-4">
                          <Match ok={actual?.fraud_risk === expected.fraud_risk} />
                        </td>
                        <td className="py-2.5 pr-4">
                          <div className="flex items-center gap-2">
                            <Match ok={clausesOk} />
                            <span className="font-mono text-[11px] text-slate-500">
                              {expected.required_citations.join(", ")}
                            </span>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
