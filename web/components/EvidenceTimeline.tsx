import type { Evidence } from "@/lib/api";
import { formatPercent, humanize } from "@/lib/format";
import { Badge, StatusBadge } from "./StatusBadge";

const ORDER = ["form", "pdf", "image", "contract", "audio"];

const SOURCE_TONE: Record<string, "brand" | "amber" | "emerald" | "slate" | "rose"> = {
  form: "brand",
  pdf: "amber",
  image: "emerald",
  contract: "slate",
  audio: "rose",
};

const IGNORED = new Set([
  "clause_id",
  "title",
  "contract_version",
  "rule_supported",
  "checks",
  "document_category",
  "extraction_method",
  "uncertain",
]);

function renderValue(value: unknown): string | null {
  if (value === null || value === undefined || value === "") return null;
  if (Array.isArray(value)) {
    return value.length ? value.map((item) => String(item)).join(", ") : null;
  }
  if (typeof value === "object") return null;
  return String(value);
}

function AttributeGrid({ evidence }: { evidence: Evidence }) {
  const attrs = evidence.attributes ?? {};
  const checks = attrs.checks ?? {};
  const rows = Object.entries(attrs).filter(
    ([key, value]) => !IGNORED.has(key) && renderValue(value) !== null,
  );

  return (
    <div className="space-y-3">
      {Object.keys(checks).length > 0 ? (
        <ul className="space-y-1.5">
          {Object.entries(checks).map(([name, check]) => (
            <li key={name} className="flex items-center justify-between gap-3 text-xs">
              <span className="text-slate-600">{humanize(name)}</span>
              <StatusBadge kind="consistency" value={check.status === "met" ? "consistent" : check.status === "not_met" ? "inconsistent" : "ambiguous"} />
            </li>
          ))}
        </ul>
      ) : null}

      {rows.length > 0 ? (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs">
          {rows.map(([key, value]) => (
            <div key={key} className="col-span-1">
              <dt className="text-[11px] uppercase tracking-wide text-slate-400">
                {humanize(key)}
              </dt>
              <dd className="break-words text-slate-700">{renderValue(value)}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </div>
  );
}

export function EvidenceTimeline({
  evidences,
  activeId,
  onSelect,
}: {
  evidences: Evidence[];
  activeId: string | null;
  onSelect: (id: string) => void;
}) {
  const groups = evidences.reduce<Record<string, Evidence[]>>((acc, evidence) => {
    (acc[evidence.source_type] ??= []).push(evidence);
    return acc;
  }, {});
  const order = [
    ...ORDER.filter((key) => groups[key]),
    ...Object.keys(groups).filter((key) => !ORDER.includes(key)).sort(),
  ];

  return (
    <div className="space-y-6">
      {order.map((source) => (
        <section key={source} className="space-y-3">
          <header className="flex items-center gap-2">
            <Badge tone={SOURCE_TONE[source] ?? "slate"}>{humanize(source)}</Badge>
            <span className="text-xs text-slate-400">
              {groups[source].length} evidence {groups[source].length === 1 ? "item" : "items"}
            </span>
          </header>

          <div className="space-y-3">
            {groups[source].map((evidence) => {
              const active = evidence.evidence_id === activeId;
              return (
                <article
                  key={evidence.evidence_id}
                  id={`evidence-${evidence.evidence_id}`}
                  className={`card scroll-mt-24 p-4 transition ${
                    active
                      ? "border-brand-300 bg-brand-50/50 ring-2 ring-brand-400"
                      : "hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <button
                      type="button"
                      onClick={() => onSelect(evidence.evidence_id)}
                      className="text-left font-mono text-xs text-brand-700 hover:underline"
                    >
                      {evidence.evidence_id}
                    </button>
                    <div className="flex items-center gap-2">
                      {evidence.attributes?.uncertain ? <Badge tone="amber">uncertain</Badge> : null}
                      <span className="chip border-slate-200 bg-slate-50 text-slate-600">
                        {formatPercent(evidence.confidence)}
                      </span>
                    </div>
                  </div>

                  <p className="mt-2 text-sm text-slate-800">{evidence.claim}</p>

                  {evidence.attributes?.extraction_method ? (
                    <p className="mt-1 text-[11px] text-slate-500">
                      Method: {humanize(String(evidence.attributes.extraction_method))}
                    </p>
                  ) : null}

                  {evidence.source_ref ? (
                    <p className="mt-1 break-all font-mono text-[11px] text-slate-400">
                      {evidence.source_ref}
                    </p>
                  ) : null}

                  <div className="mt-3 border-t border-slate-100 pt-3">
                    <AttributeGrid evidence={evidence} />
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}
