import Link from "next/link";

import type { ClaimSummary } from "@/lib/api";
import { formatDate, formatEuro, formatPercent, humanize } from "@/lib/format";
import { StatusBadge } from "./StatusBadge";

export function ClaimCard({ claim }: { claim: ClaimSummary }) {
  return (
    <Link
      href={`/claims/detail?id=${encodeURIComponent(claim.claim_id)}`}
      className="card group flex flex-col gap-4 p-5 transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="font-mono text-xs text-slate-400">{claim.claim_id}</p>
          <h3 className="mt-1 text-base font-semibold text-slate-900">
            {humanize(claim.incident_type)} claim
          </h3>
          <p className="mt-1 line-clamp-2 text-sm text-slate-500">
            {claim.description ?? "No description provided."}
          </p>
        </div>
        <StatusBadge kind="decision" value={claim.decision} />
      </div>

      <dl className="grid grid-cols-2 gap-3 border-t border-slate-100 pt-3 text-sm">
        <div>
          <dt className="label">Incident date</dt>
          <dd className="mt-0.5 text-slate-700">{formatDate(claim.incident_date)}</dd>
        </div>
        <div>
          <dt className="label">Declared amount</dt>
          <dd className="mt-0.5 text-slate-700">{formatEuro(claim.estimated_amount_eur)}</dd>
        </div>
        <div>
          <dt className="label">Route</dt>
          <dd className="mt-1">
            <StatusBadge kind="route" value={claim.route} />
          </dd>
        </div>
        <div>
          <dt className="label">Fraud risk</dt>
          <dd className="mt-1 flex items-center gap-2">
            <StatusBadge kind="risk" value={claim.fraud_risk} />
            <span className="text-xs text-slate-400">{formatPercent(claim.fraud_score)}</span>
          </dd>
        </div>
      </dl>

      <span className="text-sm font-semibold text-brand-600 group-hover:text-brand-700">
        View traceability →
      </span>
    </Link>
  );
}
