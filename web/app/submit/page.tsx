"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { ClaimReport } from "@/components/ClaimReport";
import { createDraft, confirmDraft, removeDraftDocument, updateDraft, uploadDraftDocument, type ClaimDraft, type ConfirmedDraft } from "@/lib/api";

const categories = [
  ["policy", "Insurance policy"],
  ["repair_estimate", "Repair estimate"],
  ["accident_report", "Accident report"],
  ["damage_photo", "Vehicle damage photo"],
  ["supporting_document", "Other supporting document"],
] as const;

const incidentTypes = [
  ["collision", "Collision"],
  ["mechanical_failure", "Mechanical failure"],
] as const;

function generatedClaimId(): string {
  const date = new Date().toISOString().slice(0, 10).replaceAll("-", "");
  return `CLM-${date}-${Math.random().toString(36).slice(2, 6).toUpperCase()}`;
}

function displayValue(value: unknown): string | null {
  if (value === null || value === undefined || value === "") return null;
  if (Array.isArray(value)) return value.length ? value.map(String).join(", ") : null;
  if (typeof value === "object") return null;
  return String(value);
}

function DocumentEvidencePreview({ document, draft }: { document: ClaimDraft["documents"][number]; draft: ClaimDraft }) {
  const evidence = draft.evidences.filter((item) => document.evidence_ids.includes(item.evidence_id));
  if (evidence.length === 0) return null;

  return <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3"><p className="label">Extracted information</p><div className="mt-2 grid gap-2 sm:grid-cols-2">{evidence.map((item) => { const attrs = Object.entries(item.attributes ?? {}).filter(([key, value]) => !["document_category", "extraction_method", "uncertain"].includes(key) && displayValue(value) !== null); return <div key={item.evidence_id} className="rounded-lg border border-slate-200 bg-white px-3 py-2"><div className="flex items-start justify-between gap-2"><p className="text-xs font-semibold text-slate-700">{attrs.length ? attrs.map(([key]) => key.replaceAll("_", " ")).join(" · ") : item.evidence_id}</p>{typeof item.confidence === "number" ? <span className="text-[11px] text-slate-400">{Math.round(item.confidence * 100)}% confidence</span> : null}</div>{attrs.length ? <p className="mt-1 text-sm text-slate-800">{attrs.map(([, value]) => displayValue(value)).filter(Boolean).join(" · ")}</p> : <p className="mt-1 text-sm text-slate-700">{item.claim}</p>}<p className="mt-1 break-all font-mono text-[10px] text-slate-400">{item.source_ref ?? item.evidence_id}</p></div>; })}</div></div>;
}

export default function SubmitPage() {
  const router = useRouter();
  const [draft, setDraft] = useState<ClaimDraft | null>(null);
  const [result, setResult] = useState<ConfirmedDraft | null>(null);
  const [category, setCategory] = useState("repair_estimate");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [fields, setFields] = useState({ claim_id: generatedClaimId(), policy_id: "", incident_date: "", incident_type: "collision", description: "", location: "", declared_amount_eur: "" });

  const start = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true); setError(null);
    try { setDraft(await createDraft({ ...fields, declared_amount_eur: fields.declared_amount_eur ? Number(fields.declared_amount_eur) : undefined })); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not start draft"); }
    finally { setBusy(false); }
  };

  const addDocument = async (file: File | undefined) => {
    if (!file || !draft) return;
    setBusy(true); setError(null);
    try { setDraft(await uploadDraftDocument(draft.draft_id, file, category)); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not process document"); }
    finally { setBusy(false); }
  };

  const removeDocument = async (documentId: string) => {
    if (!draft) return;
    setBusy(true); setError(null);
    try { setDraft(await removeDraftDocument(draft.draft_id, documentId)); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not remove document"); }
    finally { setBusy(false); }
  };

  const confirm = async () => {
    if (!draft) return;
    setBusy(true); setError(null);
    try { const confirmed = await confirmDraft(draft.draft_id); if (confirmed.review_case_id) router.push(`/review/detail?id=${encodeURIComponent(confirmed.review_case_id)}`); else setResult(confirmed); }
    catch (err) { setError(err instanceof Error ? err.message : "Draft needs review"); }
    finally { setBusy(false); }
  };

  const saveReview = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!draft) return;
    const values = Object.fromEntries(new FormData(event.currentTarget).entries());
    if (values.declared_amount_eur) values.declared_amount_eur = Number(values.declared_amount_eur) as unknown as string;
    setBusy(true); setError(null);
    try { setDraft(await updateDraft(draft.draft_id, values)); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not save review"); }
    finally { setBusy(false); }
  };

  if (result) return <div className="space-y-6"><div className="eyebrow">Submission complete</div><h1 className="page-title">Your claim is now traceable.</h1><p className="lede">The confirmed claim entered the existing decision pipeline. Every conclusion remains linked to evidence and contract clauses.</p>{result.grok_explanation?.available ? <section className="card border-brand-100 bg-brand-50/60 p-5"><p className="label">Generated explanation</p><p className="mt-2 text-sm leading-6 text-slate-700">{result.grok_explanation.summary}</p></section> : null}<ClaimReport data={{ claim: { ...result.decision, policy_id: result.claim.policy_id, incident_date: result.claim.incident.date, incident_type: result.claim.incident.type, description: result.claim.incident.description, estimated_amount_eur: result.claim.estimated_amount_eur ?? null, attachments: result.claim.attachments.map((attachment) => ({ ...attachment, exists: true })) }, evidence_store: result.evidence_store, decision: result.decision }} /></div>;

  return <div className="space-y-8">
    <div className="max-w-3xl"><div className="eyebrow">New claim · local processing</div><h1 className="page-title">Tell us what happened. We’ll organize the evidence.</h1><p className="lede">Enter the essentials, add documents one by one, then review what was extracted before anything is submitted for a decision.</p></div>
    <ol className="grid gap-3 sm:grid-cols-3"><li className="rounded-xl border border-brand-100 bg-brand-50/70 p-3"><span className="font-mono text-xs text-brand-600">01</span><p className="mt-1 text-sm font-semibold text-brand-900">Claim details</p><p className="mt-0.5 text-xs text-slate-500">Your declared facts</p></li><li className={`rounded-xl border p-3 ${draft ? "border-brand-100 bg-brand-50/70" : "border-slate-200 bg-white"}`}><span className="font-mono text-xs text-brand-600">02</span><p className="mt-1 text-sm font-semibold text-brand-900">Evidence review</p><p className="mt-0.5 text-xs text-slate-500">Documents and extraction</p></li><li className="rounded-xl border border-slate-200 bg-white p-3"><span className="font-mono text-xs text-slate-400">03</span><p className="mt-1 text-sm font-semibold text-slate-800">Decision route</p><p className="mt-0.5 text-xs text-slate-500">Automatic or human review</p></li></ol>
    {!draft ? <form onSubmit={start} className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div className="card p-6 sm:p-8"><div className="section-title">Claim details</div><div className="mt-6 grid gap-5 sm:grid-cols-2">
        {(["claim_id", "policy_id", "incident_date", "incident_type", "location", "declared_amount_eur"] as const).map((key) => <label key={key} className="field"><span>{key === "claim_id" ? "Claim ID (generated)" : key === "policy_id" ? "Policy ID (optional)" : key.replaceAll("_", " ")}</span>{key === "incident_type" ? <select required value={fields[key]} onChange={(e) => setFields({ ...fields, [key]: e.target.value })}>{incidentTypes.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select> : <input readOnly={key === "claim_id"} required={!["claim_id", "policy_id", "location", "declared_amount_eur"].includes(key)} type={key === "incident_date" ? "date" : key === "declared_amount_eur" ? "number" : "text"} value={fields[key]} onChange={(e) => setFields({ ...fields, [key]: e.target.value })} />}</label>)}
        <label className="field sm:col-span-2"><span>Incident description</span><textarea required rows={4} value={fields.description} onChange={(e) => setFields({ ...fields, description: e.target.value })} /></label>
      </div><button className="btn-primary mt-7" disabled={busy}>{busy ? "Creating secure draft…" : "Continue to documents"}</button></div>
      <aside className="panel-blue"><div className="section-title">Private by design</div><p className="mt-3 text-sm leading-6 text-white/80">Documents are processed locally with deterministic extraction and OCR. Nothing is sent to an external AI service.</p><div className="mt-6 border-t border-white/20 pt-5 text-xs text-white/60">You’ll be able to review every extracted value before confirmation.</div></aside>
    </form> : <div className="space-y-6">
      <div className="card p-6 sm:p-8"><div className="flex flex-wrap items-start justify-between gap-4"><div><div className="section-title">Add your documents</div><p className="mt-2 text-sm text-slate-500">Upload each file separately and tell us what it is.</p></div><span className={`status-chip ${draft.status === "needs_review" ? "status-chip-warn" : "status-chip-ok"}`}>Draft · {draft.status === "needs_review" ? "review needed" : "ready"}</span></div><div className="mt-6 flex flex-col gap-3 rounded-xl border border-dashed border-brand-300 bg-brand-50/50 p-5 sm:flex-row sm:items-end"><label className="field flex-1"><span>Document category</span><select value={category} onChange={(e) => setCategory(e.target.value)}>{categories.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label><label className="btn-primary cursor-pointer"><span>{busy ? "Processing…" : "Choose document"}</span><input type="file" className="hidden" accept=".pdf,.txt,.jpg,.jpeg,.png,.webp,.svg" disabled={busy} onChange={(e) => addDocument(e.target.files?.[0])} /></label></div>{draft.documents.length ? <div className="mt-6 divide-y divide-slate-100">{draft.documents.map((doc) => <div key={doc.document_id} className="grid gap-3 py-4"><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="font-medium text-slate-800">{doc.filename}</p><p className="mt-1 text-xs text-slate-500">{categories.find(([value]) => value === doc.category)?.[1]} · {doc.evidence_ids.length} evidence item(s)</p></div><div className="flex items-center gap-3"><span className={doc.issues.length ? "status-chip status-chip-warn" : "status-chip status-chip-ok"}>{doc.issues.length ? "Needs review" : "Processed locally"}</span><button type="button" aria-label={`Remove ${doc.filename}`} title="Remove document" onClick={() => removeDocument(doc.document_id)} disabled={busy} className="grid h-8 w-8 place-items-center rounded-full border border-slate-200 text-lg leading-none text-slate-400 transition hover:border-red-300 hover:bg-red-50 hover:text-red-600 disabled:opacity-50">×</button></div></div><DocumentEvidencePreview document={doc} draft={draft} /></div>)}</div> : <p className="mt-6 rounded-lg bg-slate-50 p-4 text-sm text-slate-500">Add at least one estimate, report, policy, or damage photo to continue.</p>}</div>
      {draft.mismatches.length > 0 ? <section className="card border-amber-200 bg-amber-50/60 p-5"><h2 className="text-sm font-semibold text-amber-950">Consistency analysis</h2><p className="mt-1 text-sm text-amber-900/80">The form and document values are both preserved. Review the difference before confirming; the system will not choose a winner automatically.</p><div className="mt-4 space-y-3">{draft.mismatches.map((mismatch) => <div key={`${mismatch.document_id}-${mismatch.field}`} className="rounded-lg border border-amber-200 bg-white/70 p-3"><p className="text-sm font-semibold text-amber-950">{mismatch.field.replaceAll("_", " ")}</p><div className="mt-2 grid gap-3 sm:grid-cols-2"><div><p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">User entered</p><p className="mt-1 text-sm text-slate-800">{String(mismatch.form_value)}</p><p className="mt-1 break-all font-mono text-[11px] text-slate-400">{mismatch.form_source}</p></div><div><p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">Extracted document value</p><p className="mt-1 text-sm text-slate-800">{String(mismatch.document_value)}</p><p className="mt-1 break-all font-mono text-[11px] text-slate-400">{mismatch.filename} · {mismatch.document_source}</p></div></div></div>)}</div><p className="mt-3 text-xs font-medium text-amber-800">This mismatch will be sent for human review after confirmation.</p></section> : null}
      {draft.issues.filter((issue) => issue.code !== "consistency_mismatch").length || draft.contradictions.length ? <div className="alert-warn"><p className="font-semibold">Review before confirming</p>{[...draft.issues.filter((issue) => issue.code !== "consistency_mismatch").map((i) => i.detail), ...draft.contradictions.map((c) => c.explanation)].map((message, index) => <p key={`${message}-${index}`} className="mt-1 text-sm">{message}</p>)}</div> : null}
      <form onSubmit={saveReview} className="card p-6"><div className="section-title">Review extracted information</div><p className="mt-2 text-sm text-slate-500">Correct anything that does not match your documents before confirmation. Conflicting values remain visible above for human review.</p><div className="mt-5 grid gap-4 sm:grid-cols-2">{Object.entries(draft.fields).map(([key, value]) => <label key={key} className="field"><span>{key.replaceAll("_", " ")}</span>{key === "incident_type" ? <select name={key} defaultValue={String(value)}>{incidentTypes.map(([optionValue, label]) => <option key={optionValue} value={optionValue}>{label}</option>)}</select> : <input name={key} defaultValue={String(value)} type={key === "incident_date" ? "date" : key === "declared_amount_eur" ? "number" : "text"} />}</label>)}</div><div className="mt-6 flex flex-wrap gap-3"><button className="btn-secondary" disabled={busy} type="submit">{busy ? "Saving…" : "Save corrections"}</button><button className="btn-primary" disabled={busy || draft.documents.length === 0} type="button" onClick={confirm}>{busy ? "Confirming…" : draft.mismatches.length > 0 ? "Confirm and send for review" : "Confirm and run decision"}</button></div></form>
      {error ? <div className="alert-error">{error}</div> : null}<Link href="/" className="text-sm font-semibold text-brand-700">Return to claims</Link>
    </div>}
  </div>;
}
