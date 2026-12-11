import type { Decision, IssueDetail } from "@/lib/api";
import { formatEuro, formatPercent, humanize } from "@/lib/format";
import { FraudGauge } from "./FraudGauge";
import { Badge, StatusBadge } from "./StatusBadge";

export function DecisionPanel({
  decision,
  activeId,
  onCitationClick,
  displayExplanation,
  displayIssues,
}: {
  decision: Decision;
  activeId: string | null;
  onCitationClick: (id: string) => void;
  displayExplanation?: string;
  displayIssues?: IssueDetail[];
}) {
  const issues = displayIssues ?? decision.issues;
  return (
    <div className="card sticky top-24 space-y-5 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <StatusBadge kind="decision" value={decision.decision} />
        <StatusBadge kind="route" value={decision.route} />
      </div>

      {decision.needs_human_review ? (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
          This claim is routed to a human reviewer. The engine has not made a final coverage
          determination.
        </p>
      ) : null}

      <FraudGauge score={decision.fraud_score} />

      <dl className="grid grid-cols-2 gap-3">
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="label">Eligible amount</dt>
          <dd className="mt-1 text-lg font-semibold text-slate-900">
            {formatEuro(decision.eligible_amount_eur)}
          </dd>
        </div>
        <div className="rounded-lg bg-slate-50 p-3">
          <dt className="label">Confidence</dt>
          <dd className="mt-1 text-lg font-semibold text-slate-900">
            {formatPercent(decision.confidence)}
          </dd>
        </div>
      </dl>

      <div>
        <p className="label">Explanation</p>
        <p className="mt-1 text-sm leading-relaxed text-slate-700">{displayExplanation ?? decision.explanation}</p>
      </div>

      {decision.fraud_signals.length > 0 ? (
        <div>
          <p className="label">Fraud signals</p>
          <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-700">
            {decision.fraud_signals.map((signal) => (
              <li key={signal}>{signal}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {decision.clause_ids.length > 0 ? (
        <div>
          <p className="label">Cited clauses</p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {decision.clause_ids.map((clause) => (
              <Badge key={clause} tone="slate">
                {clause}
              </Badge>
            ))}
          </div>
        </div>
      ) : null}

      <div>
        <div className="flex items-center justify-between">
          <p className="label">Evidence citations</p>
          <span className="text-[11px] text-slate-400">click to highlight</span>
        </div>
        <div className="mt-1 flex flex-wrap gap-1.5">
          {decision.citations.map((id) => {
            const active = id === activeId;
            return (
              <button
                key={id}
                type="button"
                onClick={() => onCitationClick(id)}
                title="Highlight the cited evidence"
                className={`rounded-md border px-2 py-1 font-mono text-[11px] transition ${
                  active
                    ? "border-brand-400 bg-brand-600 text-white"
                    : "border-slate-200 bg-white text-slate-600 hover:border-brand-300 hover:text-brand-700"
                }`}
              >
                {id}
              </button>
            );
          })}
        </div>
      </div>

      {issues.length > 0 ? (
        <div>
          <p className="label">Issues</p>
          <ul className="mt-1 space-y-2">
            {issues.map((issue, index) => (
              <li
                key={`${issue.code}-${index}`}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <span className="font-semibold text-slate-700">{humanize(issue.code)}</span>
                <span className="text-slate-500"> · {issue.source}</span>
                <p className="mt-0.5 text-slate-600">{issue.detail}</p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {decision.next_steps.length > 0 ? (
        <div>
          <p className="label">Next steps</p>
          <ol className="mt-1 list-decimal space-y-1 pl-4 text-sm text-slate-700">
            {decision.next_steps.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ol>
        </div>
      ) : null}
    </div>
  );
}
