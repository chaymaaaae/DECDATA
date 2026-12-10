"""Privacy-first claim drafts assembled from local document uploads."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
import time
from pathlib import Path

from .evidence import Issue
from .evidence import item
from .extractors import estimate
from .extractors.image import ImageExtractor
from .intake import Attachment
from .pipeline import run_decision, run_extraction
from .risk import consistency

DOCUMENT_CATEGORIES = {"policy", "repair_estimate", "accident_report", "damage_photo", "supporting_document"}
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".svg"}
ALLOWED_SUFFIXES = {".txt", ".pdf", *IMAGE_SUFFIXES}


def extract_general_document(attachment: Attachment, category: str, suffix: str) -> tuple[list[dict], list[Issue]]:
    """Extract safe, labelled facts from non-estimate documents without quote-field requirements."""
    try:
        if attachment.path.suffix.lower() == ".pdf":
            from pypdf import PdfReader
            text = "\n".join(page.extract_text() or "" for page in PdfReader(attachment.path).pages)
        else:
            text = attachment.path.read_text(encoding="utf-8")
    except Exception as exc:
        return [], [Issue("low_quality", attachment.source_ref, f"cannot read document ({type(exc).__name__})")]

    entries = []
    patterns = [
        ("policy_id", r"(?:num[ée]ro de police|policy(?:\s+number|\s+id)?|police)\s*:\s*([A-Z0-9-]+)", "The document states policy {}."),
        ("incident_date", r"(?:date du sinistre|incident date|date de l'incident)\s*:\s*(\d{4}-\d{2}-\d{2})", "The document states incident date {}."),
        ("declared_amount_eur", r"(?:montant des r[ée]parations d[ée]clar[ée]|declared amount)\s*:\s*([0-9 .]+)\s*EUR", "The document states a declared amount of {} EUR."),
    ]
    for field_name, pattern, claim_template in patterns:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        raw = match.group(1).strip()
        value = float(raw.replace(" ", "").replace(".", "")) if field_name == "declared_amount_eur" and raw.count(".") > 1 else (float(raw.replace(" ", "")) if field_name == "declared_amount_eur" else raw)
        entries.append(item(f"ev-doc-{category}-{field_name}{suffix}", "pdf", f"{attachment.source_ref}#document", claim_template.format(value), {field_name: value}))
    type_match = re.search(r"(?:type de sinistre|incident type)\s*:\s*(collision|mechanical failure|panne m[ée]canique)", text, re.I)
    if type_match:
        value = "mechanical_failure" if "mécanique" in type_match.group(1).casefold() or "mechanical" in type_match.group(1).casefold() else "collision"
        entries.append(item(f"ev-doc-{category}-incident-type{suffix}", "pdf", f"{attachment.source_ref}#document", f"The document states incident type {value}.", {"incident_type": value}))
    location = re.search(r"(?:lieu|location)\s*:\s*(.+)", text, re.I)
    if location:
        entries.append(item(f"ev-doc-{category}-location{suffix}", "pdf", f"{attachment.source_ref}#document", f"The document states location {location.group(1).strip()}.", {"location": location.group(1).strip()}))
    if category == "accident_report":
        description = re.search(r"Description des faits\s*\n(.+?)(?:\nMontant d[ée]clar[ée]|\Z)", text, re.I | re.S)
        if description:
            value = " ".join(description.group(1).split())
            entries.append(item(f"ev-doc-{category}-description{suffix}", "pdf", f"{attachment.source_ref}#document", f"The report describes: {value}", {"description": value}))
    return entries, []


@dataclass
class DraftDocument:
    document_id: str
    category: str
    filename: str
    path: Path
    entries: list[dict] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)


@dataclass
class ClaimDraft:
    draft_id: str
    root: Path
    fields: dict
    documents: list[DraftDocument] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: float = field(default_factory=lambda: time.time() + 60 * 60)

    def entries(self) -> list[dict]:
        result = []
        for key, value in self.fields.items():
            if value in (None, ""):
                continue
            labels = {
                "policy_id": ("ev-form-policy-id", "The claimant references policy {}."),
                "incident_date": ("ev-form-incident-date", "The claimant reports an incident date of {}."),
                "incident_type": ("ev-form-incident-type", "The claimant classifies the event as {}."),
                "description": ("ev-form-incident-description", "The claimant describes: {}"),
                "location": ("ev-form-incident-location", "The claimant reports the incident location as {}."),
                "declared_amount_eur": ("ev-form-declared-amount", "The claimant reports an estimated repair amount of {} EUR."),
            }
            if key in labels:
                evidence_id, claim = labels[key]
                result.append({"evidence_id": evidence_id, "source_type": "form", "source_ref": f"draft:{self.draft_id}#/{key}",
                               "claim": claim.format(value), "attributes": {key: value}, "confidence": 1.0})
        for document in self.documents:
            result.extend(document.entries)
        return result

    def snapshot(self) -> dict:
        findings = consistency.audit(self.entries())
        issues = self.issues + [issue for doc in self.documents for issue in doc.issues]
        return {
            "draft_id": self.draft_id,
            "status": "needs_review" if issues or findings else "ready",
            "created_at": self.created_at,
            "fields": self.fields,
            "documents": [{"document_id": doc.document_id, "category": doc.category,
                            "filename": doc.filename, "evidence_ids": [e["evidence_id"] for e in doc.entries],
                            "issues": [issue.__dict__ for issue in doc.issues]} for doc in self.documents],
            "evidences": self.entries(),
            "issues": [issue.__dict__ for issue in issues],
            "contradictions": [{"code": finding.code, "explanation": finding.explanation,
                                 "evidence_ids": list(finding.evidence_ids)} for finding in findings],
        }


class DraftStore:
    """In-memory draft index with isolated temporary workspaces."""

    def __init__(self, settings, images: ImageExtractor):
        self.settings = settings
        self.images = images
        self._drafts: dict[str, ClaimDraft] = {}

    def cleanup_expired(self) -> None:
        now = time.time()
        for draft_id, draft in list(self._drafts.items()):
            if draft.expires_at <= now:
                shutil.rmtree(draft.root, ignore_errors=True)
                self._drafts.pop(draft_id, None)

    def create(self, fields: dict) -> dict:
        self.cleanup_expired()
        fields = dict(fields)
        fields.setdefault("claim_id", f"CLM-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:4].upper()}")
        required = ("incident_date", "incident_type", "description")
        missing = [key for key in required if not str(fields.get(key, "")).strip()]
        if missing:
            raise ValueError("missing required claim fields: " + ", ".join(missing))
        draft_id = uuid.uuid4().hex
        root = Path(tempfile.mkdtemp(prefix=f"vericlaim-draft-{draft_id}-"))
        draft = ClaimDraft(draft_id, root, {key: value for key, value in fields.items() if value not in (None, "")})
        self._drafts[draft_id] = draft
        return draft.snapshot()

    def get(self, draft_id: str) -> ClaimDraft:
        self.cleanup_expired()
        try:
            return self._drafts[draft_id]
        except KeyError as exc:
            raise KeyError(draft_id) from exc

    def update(self, draft_id: str, fields: dict) -> dict:
        draft = self.get(draft_id)
        draft.fields.update({key: value for key, value in fields.items() if value is not None})
        return draft.snapshot()

    def add_document(self, draft_id: str, filename: str, category: str, payload: bytes) -> dict:
        draft = self.get(draft_id)
        suffix = Path(filename).suffix.lower()
        if category not in DOCUMENT_CATEGORIES:
            raise ValueError(f"unsupported document category: {category}")
        if suffix not in ALLOWED_SUFFIXES:
            raise ValueError(f"unsupported file type: {filename}")
        if len(payload) > self.settings.max_file_bytes:
            raise ValueError("file exceeds the size limit")
        document_id = uuid.uuid4().hex
        safe_name = f"{document_id}{suffix}"
        path = draft.root / safe_name
        path.write_bytes(payload)
        source_ref = filename
        attachment_kind = "image" if suffix in IMAGE_SUFFIXES else "pdf"
        attachment = Attachment(len(draft.documents) + 1, path, source_ref, attachment_kind)
        if category == "damage_photo":
            entries, issues = self.images.extract(attachment)
        elif category == "repair_estimate":
            entries, issues = estimate.extract(attachment, f"-{len(draft.documents) + 1}")
        else:
            entries, issues = extract_general_document(attachment, category, f"-{len(draft.documents) + 1}")
        document = DraftDocument(document_id, category, filename, path, entries, issues)
        draft.documents.append(document)
        draft_fields = {"policy_id", "incident_date", "incident_type", "description", "location", "declared_amount_eur"}
        for entry in entries:
            for field_name, extracted in entry.get("attributes", {}).items():
                if field_name not in draft_fields:
                    continue
                current = draft.fields.get(field_name)
                if current in (None, ""):
                    draft.fields[field_name] = extracted
                elif field_name in {"policy_id", "incident_date", "incident_type", "declared_amount_eur"} and str(current) != str(extracted):
                    draft.issues.append(Issue("needs_human_review", filename,
                                              f"document value for {field_name} conflicts with the claim form", category))
        return draft.snapshot()

    def remove_document(self, draft_id: str, document_id: str) -> dict:
        draft = self.get(draft_id)
        document = next((doc for doc in draft.documents if doc.document_id == document_id), None)
        if document is None:
            raise ValueError("document not found")
        document.path.unlink(missing_ok=True)
        draft.documents.remove(document)
        draft.issues = [issue for issue in draft.issues if issue.source != document.filename]
        return draft.snapshot()

    def confirm(self, draft_id: str) -> dict:
        draft = self.get(draft_id)
        snapshot = draft.snapshot()
        if not str(draft.fields.get("policy_id", "")).strip():
            raise ValueError("policy_id is required before confirmation; add it from the policy document")
        attachments = []
        for document in draft.documents:
            kind = "image" if document.category == "damage_photo" else "document"
            attachments.append({"type": kind, "path": document.path.name})
        if not attachments:
            raise ValueError("at least one supporting document is required")
        claim = {
            "claim_id": draft.fields["claim_id"],
            "policy_id": draft.fields["policy_id"],
            "incident": {"date": draft.fields["incident_date"], "type": draft.fields["incident_type"],
                         **{key: draft.fields[key] for key in ("description", "location") if key in draft.fields}},
            "attachments": attachments,
        }
        if "declared_amount_eur" in draft.fields:
            claim["estimated_amount_eur"] = draft.fields["declared_amount_eur"]
        claim_path = draft.root / "claim.json"
        claim_path.write_text(json.dumps(claim), encoding="utf-8")
        store = run_extraction(claim_path, None, schema_path=self.settings.schema, images=self.images,
                               policies_path=self.settings.policies, contract_path=self.settings.contract)
        decision = run_decision(store)
        if snapshot["issues"] or snapshot["contradictions"]:
            review_reasons = [issue["detail"] for issue in snapshot["issues"]]
            review_reasons.extend(item["explanation"] for item in snapshot["contradictions"])
            decision = {
                **decision,
                "decision": "undetermined",
                "route": "human_review",
                "fraud_risk": "unknown",
                "eligible_amount_eur": None,
                "confidence": 0.0,
                "needs_human_review": True,
                "explanation": "The submitted documents and claim form need human review. " + " ".join(review_reasons),
                "issues": decision["issues"] + snapshot["issues"],
                "next_steps": ["Review the highlighted document values and confirm the correct claim information."],
            }
        result = {"draft": draft.snapshot(), "claim": claim, "evidence_store": store, "decision": decision}
        shutil.rmtree(draft.root, ignore_errors=True)
        self._drafts.pop(draft_id, None)
        return result
