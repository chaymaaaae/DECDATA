"""In-memory human-review cases with isolated local document copies."""

from __future__ import annotations

import shutil
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path


class ReviewCaseStore:
    """Keep review cases available after a draft is finalized.

    This is intentionally process-local for the prototype. Files are copied into
    an isolated temporary directory so reviewers can open the submitted evidence
    after the draft workspace has been cleaned up.
    """

    def __init__(self) -> None:
        self._cases: dict[str, dict] = {}

    def stage_documents(self, documents: list) -> dict:
        root = Path(tempfile.mkdtemp(prefix="vericlaim-review-staged-"))
        copied = []
        for document in documents:
            suffix = document.path.suffix.lower()
            target = root / f"{document.document_id}{suffix}"
            shutil.copy2(document.path, target)
            copied.append({
                "document_id": document.document_id,
                "filename": document.filename,
                "category": document.category,
                "path": target,
                "evidence_ids": [entry["evidence_id"] for entry in document.entries],
            })
        return {"root": root, "documents": copied}

    def discard_stage(self, staged: dict) -> None:
        shutil.rmtree(staged["root"], ignore_errors=True)

    def create(self, result: dict, staged: dict) -> str:
        case_id = f"HRC-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
        root = staged["root"]
        copied = staged["documents"]
        self._cases[case_id] = {
            "case_id": case_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "status": "open",
            "root": root,
            "claim": result["claim"],
            "draft": result["draft"],
            "evidence_store": result["evidence_store"],
            "decision": result["decision"],
            "documents": copied,
            "grok_explanation": None,
        }
        return case_id

    def list(self) -> list[dict]:
        return [self._summary(case) for case in self._cases.values()]

    def get(self, case_id: str) -> dict:
        try:
            return self._cases[case_id]
        except KeyError as exc:
            raise KeyError(case_id) from exc

    def document_path(self, case_id: str, document_id: str) -> Path:
        case = self.get(case_id)
        for document in case["documents"]:
            if document["document_id"] == document_id:
                path = document["path"]
                if path.is_file() and path.parent == case["root"]:
                    return path
                break
        raise KeyError(document_id)

    @staticmethod
    def _summary(case: dict) -> dict:
        decision = case["decision"]
        return {
            "case_id": case["case_id"],
            "created_at": case["created_at"],
            "status": case["status"],
            "claim_id": case["claim"]["claim_id"],
            "decision": decision["decision"],
            "route": decision["route"],
            "fraud_risk": decision["fraud_risk"],
            "needs_human_review": decision["needs_human_review"],
            "document_count": len(case["documents"]),
            "grok_available": bool(case["grok_explanation"]),
        }

    def payload(self, case_id: str, document_url) -> dict:
        case = self.get(case_id)
        documents = [{
            "document_id": document["document_id"],
            "filename": document["filename"],
            "category": document["category"],
            "evidence_ids": document["evidence_ids"],
            "url": document_url(case_id, document["document_id"]),
        } for document in case["documents"]]
        return {
            "case_id": case["case_id"],
            "created_at": case["created_at"],
            "status": case["status"],
            "claim": case["claim"],
            "draft": case["draft"],
            "documents": documents,
            "evidence_store": case["evidence_store"],
            "decision": case["decision"],
            "grok_explanation": case["grok_explanation"],
        }

    def set_explanation(self, case_id: str, explanation: dict) -> None:
        self.get(case_id)["grok_explanation"] = explanation
