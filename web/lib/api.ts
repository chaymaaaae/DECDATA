const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "";

export type EvidenceAttributes = Record<string, unknown> & {
  clause_id?: string;
  title?: string;
  contract_version?: string;
  rule_supported?: boolean;
  checks?: Record<string, { status: string; evidence_ids: string[] }>;
  retrieval_rank?: number;
  retrieval_score?: number;
};

export type Evidence = {
  evidence_id: string;
  source_type: string;
  source_ref?: string;
  claim: string;
  confidence: number;
  attributes?: EvidenceAttributes;
};

export type FraudFinding = {
  code: string;
  explanation: string;
  evidence_ids: string[];
  weight: number;
};

export type IssueDetail = {
  code: string;
  source: string;
  detail: string;
  kind?: string;
};

export type EvidenceStore = {
  claim_id: string;
  domain: string;
  evidences: Evidence[];
  fraud: { score: number; signals: string[]; findings?: FraudFinding[] };
  consistency: { status: string; issues: string[]; issue_details?: IssueDetail[] };
};

export type Decision = {
  claim_id: string;
  decision: string;
  route: string;
  fraud_score: number;
  fraud_signals: string[];
  fraud_risk: string;
  eligible_amount_eur: number | null;
  citations: string[];
  clause_ids: string[];
  confidence: number;
  needs_human_review: boolean;
  explanation: string;
  issues: IssueDetail[];
  next_steps: string[];
};

export type GrokExplanation = {
  available: boolean;
  message?: string;
  summary?: string;
  why_review?: string[];
  reviewer_checklist?: string[];
  evidence_ids?: string[];
  model?: string;
};

export type Attachment = {
  path: string;
  type?: string | null;
  category?: string | null;
  exists: boolean;
};

export type ClaimSummary = {
  claim_id: string;
  policy_id?: string | null;
  incident_date?: string | null;
  incident_type?: string | null;
  description?: string | null;
  estimated_amount_eur?: number | null;
  decision: string;
  route: string;
  fraud_score: number;
  fraud_risk: string;
  needs_human_review: boolean;
};

export type ClaimDetail = {
  claim: ClaimSummary & { attachments: Attachment[] };
  evidence_store: EvidenceStore;
  decision: Decision;
};

export type ExpectedCase = {
  claim_id: string;
  coverage_decision: string;
  route: string;
  fraud_risk: string;
  required_citations: string[];
};

export type ClaimMetrics = {
  cases: number;
  published: number;
  coverage_correct: number;
  routing_correct: number;
  required_clauses_correct: number;
  review_rate: number;
  routing_precision: Record<string, number>;
  fraud_review: {
    threshold: number;
    tp: number;
    fp: number;
    fn: number;
    tn: number;
    precision: number;
    recall: number;
    f1: number;
  };
  latency_ms: { mean: number; p95_nearest_rank: number };
  reference_extraction?: { claim_id: string; reference_fields: number; exact_matches: number } | null;
  rows: Array<Record<string, unknown>>;
};

export type ReferenceResponse = {
  expected: ExpectedCase[];
  metrics: { development?: ClaimMetrics; held_out_synthetic?: ClaimMetrics | null } | null;
};

export type DraftIssue = { code: string; source: string; detail: string; kind?: string };
export type DraftMismatch = {
  code: "consistency_mismatch";
  field: string;
  form_value: string | number;
  form_source: string;
  document_value: string | number;
  document_source: string;
  document_id: string;
  filename: string;
  category: string;
};
export type DraftEvidence = Evidence;
export type ClaimDraft = {
  draft_id: string;
  status: string;
  created_at: string;
  fields: Record<string, string | number>;
  documents: Array<{
    document_id: string;
    category: string;
    filename: string;
    evidence_ids: string[];
    issues: DraftIssue[];
  }>;
  evidences: DraftEvidence[];
  issues: DraftIssue[];
  mismatches: DraftMismatch[];
  contradictions: Array<{ code: string; explanation: string; evidence_ids: string[] }>;
};

export type ConfirmedDraft = {
  draft: ClaimDraft;
  claim: {
    claim_id: string;
    policy_id: string;
    incident: {
      date: string;
      type: string;
      description?: string;
      location?: string;
    };
    estimated_amount_eur?: number;
    attachments: Array<{ path: string; type: string; category?: string }>;
  };
  evidence_store: EvidenceStore;
  decision: Decision;
  review_case_id?: string;
  grok_explanation?: {
    available: boolean;
    summary?: string;
    why_review?: string[];
    reviewer_checklist?: string[];
    message?: string;
    model?: string;
  };
};

export type ReviewCaseSummary = {
  case_id: string;
  created_at: string;
  status: string;
  claim_id: string;
  decision: string;
  route: string;
  fraud_risk: string;
  needs_human_review: boolean;
  document_count: number;
  grok_available: boolean;
};

export type ReviewCase = {
  case_id: string;
  created_at: string;
  status: string;
  claim: ConfirmedDraft["claim"];
  draft: ClaimDraft;
  documents: Array<{
    document_id: string;
    filename: string;
    category: string;
    evidence_ids: string[];
    url: string;
  }>;
  evidence_store: EvidenceStore;
  decision: Decision;
  grok_explanation: {
    available: boolean;
    message?: string;
    summary?: string;
    why_review?: string[];
    reviewer_checklist?: string[];
    evidence_ids?: string[];
    model?: string;
  } | null;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
  });
  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      if (body && typeof body.detail === "string") detail = body.detail;
    } catch {
      /* keep the status message */
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function getClaims(): Promise<ClaimSummary[]> {
  return request<ClaimSummary[]>("/api/claims");
}

export function getClaim(claimId: string): Promise<ClaimDetail> {
  return request<ClaimDetail>(`/api/claims/${encodeURIComponent(claimId)}`);
}

export function getEvidence(claimId: string): Promise<EvidenceStore> {
  return request<EvidenceStore>(`/api/claims/${encodeURIComponent(claimId)}/evidence`);
}

export function getDecision(claimId: string): Promise<Decision> {
  return request<Decision>(`/api/claims/${encodeURIComponent(claimId)}/decision`);
}

export function explainClaim(claimId: string): Promise<GrokExplanation> {
  return request<GrokExplanation>(`/api/claims/${encodeURIComponent(claimId)}/explain`, { method: "POST" });
}

export function getReference(): Promise<ReferenceResponse> {
  return request<ReferenceResponse>("/api/reference");
}

export function uploadClaim(file: File, claimId?: string): Promise<ClaimDetail> {
  const form = new FormData();
  form.append("archive", file);
  if (claimId && claimId.trim()) form.append("claim_id", claimId.trim());
  return request<ClaimDetail>("/api/claims", { method: "POST", body: form });
}

export function createDraft(fields: Record<string, unknown>): Promise<ClaimDraft> {
  return request<ClaimDraft>("/api/drafts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields) });
}

export function updateDraft(draftId: string, fields: Record<string, unknown>): Promise<ClaimDraft> {
  return request<ClaimDraft>(`/api/drafts/${encodeURIComponent(draftId)}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(fields) });
}

export function uploadDraftDocument(draftId: string, file: File, category: string): Promise<ClaimDraft> {
  const form = new FormData();
  form.append("document", file);
  form.append("category", category);
  return request<ClaimDraft>(`/api/drafts/${encodeURIComponent(draftId)}/documents`, { method: "POST", body: form });
}

export function removeDraftDocument(draftId: string, documentId: string): Promise<ClaimDraft> {
  return request<ClaimDraft>(`/api/drafts/${encodeURIComponent(draftId)}/documents/${encodeURIComponent(documentId)}`, { method: "DELETE" });
}

export function confirmDraft(draftId: string): Promise<ConfirmedDraft> {
  return request<ConfirmedDraft>(`/api/drafts/${encodeURIComponent(draftId)}/confirm`, { method: "POST" });
}

export function getReviewCases(): Promise<ReviewCaseSummary[]> {
  return request<ReviewCaseSummary[]>("/api/review-cases");
}

export function getReviewCase(caseId: string): Promise<ReviewCase> {
  return request<ReviewCase>(`/api/review-cases/${encodeURIComponent(caseId)}`);
}

export function explainReviewCase(caseId: string): Promise<ReviewCase> {
  return request<ReviewCase>(`/api/review-cases/${encodeURIComponent(caseId)}/explain`, { method: "POST" });
}
