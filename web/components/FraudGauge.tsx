import { formatPercent } from "@/lib/format";

export function FraudGauge({ score }: { score: number }) {
  const clamped = Math.max(0, Math.min(1, score));
  const color =
    clamped >= 0.6 ? "bg-rose-500" : clamped >= 0.3 ? "bg-amber-500" : "bg-emerald-500";

  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="label">Fraud risk score</span>
        <span className="text-lg font-semibold text-slate-900">{formatPercent(clamped)}</span>
      </div>
      <div className="relative mt-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${clamped * 100}%` }} />
        <span
          className="absolute top-0 h-full border-l-2 border-dashed border-slate-400"
          style={{ left: "60%" }}
          aria-hidden
        />
      </div>
      <div className="mt-1 flex justify-between text-[11px] text-slate-400">
        <span>0%</span>
        <span>review threshold 60%</span>
        <span>100%</span>
      </div>
    </div>
  );
}
