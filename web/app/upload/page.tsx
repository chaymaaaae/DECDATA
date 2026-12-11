"use client";

import { useCallback, useRef, useState, type FormEvent } from "react";

import { ClaimReport } from "@/components/ClaimReport";
import { ErrorState } from "@/components/States";
import { uploadClaim, type ClaimDetail } from "@/lib/api";
import Link from "next/link";

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function UploadPage() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [claimId, setClaimId] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ClaimDetail | null>(null);

  const selectFile = useCallback((candidate: File | null) => {
    if (!candidate) return;
    if (!candidate.name.toLowerCase().endsWith(".zip")) {
      setError("Please choose a .zip archive of the claim folder.");
      return;
    }
    setError(null);
    setResult(null);
    setFile(candidate);
  }, []);

  const onSubmit = useCallback(
    async (event: FormEvent) => {
      event.preventDefault();
      if (!file) {
        setError("Choose a claim .zip archive first.");
        return;
      }
      setLoading(true);
      setError(null);
      setResult(null);
      try {
        const data = await uploadClaim(file, claimId);
        setResult(data);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Upload failed.");
      } finally {
        setLoading(false);
      }
    },
    [file, claimId],
  );

  const reset = useCallback(() => {
    setFile(null);
    setClaimId("");
    setError(null);
    setResult(null);
    if (inputRef.current) inputRef.current.value = "";
  }, []);

  return (
    <div className="space-y-8">
      <div>
        <div className="eyebrow">Compatibility intake</div>
        <h1 className="page-title">Run a ZIP claim package.</h1>
        <p className="mt-1 text-sm text-slate-500">
          This is the historical package workflow. For the primary privacy-first experience, enter
          the form and upload documents one at a time on <Link href="/submit/" className="font-semibold text-brand-700 hover:underline">Submit claim</Link>.
        </p>
      </div>

      {!result ? (
        <form onSubmit={onSubmit} className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="space-y-4">
            <div
              onDragOver={(event) => {
                event.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                selectFile(event.dataTransfer.files?.[0] ?? null);
              }}
              onClick={() => inputRef.current?.click()}
              role="button"
              tabIndex={0}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") inputRef.current?.click();
              }}
              className={`card flex cursor-pointer flex-col items-center justify-center gap-2 border-dashed px-6 py-14 text-center transition ${
                dragging ? "border-brand-400 bg-brand-50" : "hover:border-brand-300"
              }`}
            >
              <p className="text-sm font-semibold text-slate-700">
                {file ? file.name : "Drop a claim .zip here, or click to browse"}
              </p>
              <p className="text-xs text-slate-400">
                {file ? formatSize(file.size) : "ZIP containing claim.json and its attachments"}
              </p>
              <input
                ref={inputRef}
                type="file"
                accept=".zip,application/zip"
                className="hidden"
                onChange={(event) => selectFile(event.target.files?.[0] ?? null)}
              />
            </div>

            <div>
              <label htmlFor="claim-id" className="label">
                Claim ID (only for list-format claim.json)
              </label>
              <input
                id="claim-id"
                type="text"
                value={claimId}
                onChange={(event) => setClaimId(event.target.value)}
                placeholder="e.g. CLM-SYN-001"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-800 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
              />
            </div>

            {error ? <ErrorState message={error} onRetry={reset} /> : null}

            <div className="flex items-center gap-3">
              <button type="submit" className="btn-primary" disabled={loading || !file}>
                {loading ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/50 border-t-white" />
                    Running pipeline…
                  </>
                ) : (
                  "Run claim pipeline"
                )}
              </button>
              <button type="button" className="btn-secondary" onClick={reset} disabled={loading}>
                Clear
              </button>
            </div>
          </div>

          <aside className="card space-y-3 p-5 text-sm text-slate-600">
              <p className="text-sm font-semibold text-slate-800">Archive layout</p>
            <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-relaxed text-slate-100">
{`claim.zip
├─ claim.json
├─ repair-estimate.pdf
├─ repair-estimate.jpg   ({"type":"document"})
└─ damage-front.jpg      ({"type":"image"})`}
            </pre>
            <p>
              Attachment paths are relative to <code className="font-mono">claim.json</code>. Mark
              scanned estimates with <code className="font-mono">"type": "document"</code> and
              damage photos with <code className="font-mono">"type": "image"</code>.
            </p>
            <p className="text-xs text-slate-400">
              Limits: 64 MB archive, 200 files, 32 MB per file. Symbolic links and path traversal
              are rejected.
            </p>
          </aside>
        </form>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3">
            <p className="text-sm text-emerald-800">
              Pipeline finished for{" "}
              <span className="font-mono font-semibold">{result.claim.claim_id}</span>.
            </p>
            <button type="button" className="btn-secondary" onClick={reset}>
              Upload another claim
            </button>
          </div>
          <ClaimReport data={result} />
        </div>
      )}
    </div>
  );
}
