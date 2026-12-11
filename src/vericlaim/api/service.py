"""Serve the existing extraction and decision pipeline over HTTP.

The service only orchestrates code that already exists: it calls
``run_extraction`` to build an ``EvidenceStore`` and ``run_decision`` to
arbitrate it. It never opens the raw attachments on behalf of the arbiter.
"""

import io
import json
import os
import shutil
import stat
import tempfile
import threading
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from ..extractors.image import ImageExtractor
from ..drafts import DraftStore
from ..explain import GrokExplainer
from ..pipeline import run_decision, run_extraction
from ..review import ReviewCaseStore

ROOT = Path(__file__).resolve().parents[3]


def _load_local_env(root: Path) -> None:
    """Load simple KEY=VALUE settings without placing secrets in source control."""
    path = root / ".env"
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value

ALLOWED_SUFFIXES = {".json", ".txt", ".pdf", ".jpg", ".jpeg", ".png", ".webp", ".svg"}
MAX_CLAIM_JSON = "claim.json"


@dataclass(frozen=True)
class Settings:
    schema: Path
    source: Path
    fixtures: Path
    policies: Path
    contract: Path
    weights: Path
    max_archive_bytes: int = 64 * 1024 * 1024
    max_uncompressed_bytes: int = 128 * 1024 * 1024
    max_file_bytes: int = 32 * 1024 * 1024
    max_files: int = 200

    @classmethod
    def from_root(cls, root: Path = ROOT) -> "Settings":
        return cls(
            schema=root / "contracts/evidence-store.schema.json",
            source=root / "data/synthetic-dataset/claims.json",
            fixtures=root / "data/sample-claim",
            policies=root / "data/synthetic-dataset/policies.json",
            contract=root / "data/synthetic-dataset/contracts/auto-policy-synthetic.md",
            weights=root / "data/raw/vehide-yolo-full/detector/weights/best.pt",
        )


def _attachment_refs(raw: dict) -> list[str]:
    refs = []
    items = raw.get("attachments", [])
    if not isinstance(items, list):
        return refs
    for item in items:
        ref = item.get("path") if isinstance(item, dict) else item
        if isinstance(ref, str) and ref.strip():
            refs.append(ref)
    return refs


def _describe_attachments(raw: dict, base: Path) -> list[dict]:
    described = []
    items = raw.get("attachments", [])
    if not isinstance(items, list):
        return described
    for item in items:
        ref = item.get("path") if isinstance(item, dict) else item
        declared = item.get("type") if isinstance(item, dict) else None
        if not isinstance(ref, str) or not ref.strip():
            continue
        category = item.get("category") if isinstance(item, dict) else None
        if category not in {"policy", "repair_estimate", "accident_report", "damage_photo", "supporting_document"}:
            category = "damage_photo" if declared == "image" else "repair_estimate" if declared == "document" else "supporting_document"
        described.append({"path": ref, "type": declared, "category": category,
                          "exists": (base / ref).is_file()})
    return described


def _summarize(raw: dict, decision: dict) -> dict:
    incident = raw.get("incident") if isinstance(raw.get("incident"), dict) else {}
    amount = incident.get("estimated_amount_eur", raw.get("estimated_amount_eur"))
    policy = raw.get("policy") if isinstance(raw.get("policy"), dict) else {}
    return {
        "claim_id": raw.get("claim_id"),
        "policy_id": raw.get("policy_id", policy.get("policy_id")),
        "incident_date": incident.get("date"),
        "incident_type": incident.get("type"),
        "description": incident.get("description"),
        "estimated_amount_eur": amount,
        "decision": decision["decision"],
        "route": decision["route"],
        "fraud_score": decision["fraud_score"],
        "fraud_risk": decision["fraud_risk"],
        "needs_human_review": decision["needs_human_review"],
    }


class ClaimService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_root()
        _load_local_env(ROOT)
        self._cache: dict[str, tuple[dict, dict]] = {}
        self._cache_lock = threading.Lock()
        self._run_lock = threading.Lock()
        self._images = ImageExtractor(
            self.settings.fixtures,
            self.settings.weights if self.settings.weights.is_file() else None,
        )
        self._drafts = DraftStore(self.settings, self._images)
        self._reviews = ReviewCaseStore()
        self._grok = GrokExplainer()

    # -- repository fixtures ------------------------------------------------

    def _records(self) -> list[dict]:
        raw = json.loads(self.settings.source.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            return [raw]
        if isinstance(raw, list):
            return [item for item in raw if isinstance(item, dict)]
        raise ValueError("claim source must be an object or a list")

    def claim_ids(self) -> list[str]:
        return [record["claim_id"] for record in self._records() if record.get("claim_id")]

    def _record(self, claim_id: str) -> dict:
        for record in self._records():
            if record.get("claim_id") == claim_id:
                return record
        raise KeyError(claim_id)

    def _result(self, claim_id: str) -> tuple[dict, dict]:
        with self._cache_lock:
            cached = self._cache.get(claim_id)
        if cached is not None:
            return cached
        with self._run_lock:
            with self._cache_lock:
                cached = self._cache.get(claim_id)
            if cached is not None:
                return cached
            store = run_extraction(
                self.settings.source,
                claim_id,
                schema_path=self.settings.schema,
                images=self._images,
                policies_path=self.settings.policies,
                contract_path=self.settings.contract,
            )
            decision = run_decision(store)
            cached = (store, decision)
            with self._cache_lock:
                self._cache[claim_id] = cached
            return cached

    # -- read endpoints -----------------------------------------------------

    def claims(self) -> list[dict]:
        summaries = []
        for claim_id in self.claim_ids():
            _, decision = self._result(claim_id)
            summaries.append(_summarize(self._record(claim_id), decision))
        return summaries

    def claim(self, claim_id: str) -> dict:
        record = self._record(claim_id)
        store, decision = self._result(claim_id)
        raw = dict(record)
        raw["attachments"] = _describe_attachments(record, self.settings.source.parent)
        return {"claim": _summarize(record, decision) | {"attachments": raw["attachments"]},
                "evidence_store": store, "decision": decision}

    def evidence(self, claim_id: str) -> dict:
        self._record(claim_id)
        return self._result(claim_id)[0]

    def decision(self, claim_id: str) -> dict:
        self._record(claim_id)
        return self._result(claim_id)[1]

    def explain_claim(self, claim_id: str) -> dict:
        record = self._record(claim_id)
        store, decision = self._result(claim_id)
        return self._grok.explain({
            "claim": _summarize(record, decision),
            "evidence_store": store,
            "decision": decision,
        })

    def reference(self) -> dict:
        root = self.settings.schema.parents[1]
        expected_path = self.settings.source.parent / "expected-results.json"
        metrics_path = root / "results/claim-metrics.json"
        expected = json.loads(expected_path.read_text(encoding="utf-8")) if expected_path.is_file() else []
        metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.is_file() else None
        return {"expected": expected, "metrics": metrics}

    # -- privacy-first draft workflow --------------------------------------

    def create_draft(self, fields: dict) -> dict:
        return self._drafts.create(fields)

    def draft(self, draft_id: str) -> dict:
        return self._drafts.get(draft_id).snapshot()

    def update_draft(self, draft_id: str, fields: dict) -> dict:
        return self._drafts.update(draft_id, fields)

    def validate_draft(self, draft_id: str) -> dict:
        return self._drafts.get(draft_id).snapshot()

    def add_draft_document(self, draft_id: str, filename: str, category: str, payload: bytes) -> dict:
        return self._drafts.add_document(draft_id, filename, category, payload)

    def remove_draft_document(self, draft_id: str, document_id: str) -> dict:
        return self._drafts.remove_document(draft_id, document_id)

    def confirm_draft(self, draft_id: str) -> dict:
        draft = self._drafts.get(draft_id)
        staged = self._reviews.stage_documents(draft.documents)
        try:
            result = self._drafts.confirm(draft_id)
            if result["decision"].get("needs_human_review"):
                result["review_case_id"] = self._reviews.create(result, staged)
            else:
                self._reviews.discard_stage(staged)
                if self._grok.configured:
                    result["grok_explanation"] = self._grok.explain(result)
            return result
        except Exception:
            self._reviews.discard_stage(staged)
            raise

    def review_cases(self) -> list[dict]:
        return self._reviews.list()

    def review_case(self, case_id: str) -> dict:
        return self._reviews.payload(case_id, lambda cid, did: f"/api/review-cases/{cid}/documents/{did}")

    def review_document(self, case_id: str, document_id: str) -> Path:
        return self._reviews.document_path(case_id, document_id)

    def explain_review_case(self, case_id: str) -> dict:
        case = self._reviews.get(case_id)
        if case["grok_explanation"] is None:
            explanation = self._grok.explain(case)
            self._reviews.set_explanation(case_id, explanation)
        return self._reviews.payload(case_id, lambda cid, did: f"/api/review-cases/{cid}/documents/{did}")

    # -- upload endpoint ----------------------------------------------------

    def run_upload(self, archive: bytes, claim_id: str | None = None) -> dict:
        if not archive:
            raise ValueError("empty archive")
        if len(archive) > self.settings.max_archive_bytes:
            raise ValueError("archive exceeds the size limit")
        with tempfile.TemporaryDirectory(prefix="vericlaim-upload-") as tmp:
            root = Path(tmp).resolve()
            self._extract(archive, root)
            claim_file = self._find_claim_file(root)
            resolved_id, record = self._select_record(claim_file, claim_id)
            self._validate_attachments(claim_file, record, root)
            store = run_extraction(
                claim_file,
                resolved_id,
                schema_path=self.settings.schema,
                images=self._images,
                policies_path=self.settings.policies,
                contract_path=self.settings.contract,
            )
            decision = run_decision(store)
            base = claim_file.parent
            return {"claim": _summarize(record, decision)
                    | {"attachments": _describe_attachments(record, base)},
                    "evidence_store": store, "decision": decision}

    def _extract(self, archive: bytes, root: Path) -> None:
        try:
            with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
                members = [info for info in bundle.infolist() if not info.is_dir()]
                if not members:
                    raise ValueError("archive is empty")
                if len(members) > self.settings.max_files:
                    raise ValueError("archive contains too many files")
                total = 0
                for info in members:
                    self._validate_member(info)
                    total += info.file_size
                    if total > self.settings.max_uncompressed_bytes:
                        raise ValueError("archive expands beyond the size limit")
                for info in members:
                    target = root.joinpath(*PurePosixPath(info.filename).parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(info) as source, target.open("wb") as destination:
                        shutil.copyfileobj(source, destination)
        except zipfile.BadZipFile as exc:
            raise ValueError("uploaded file is not a valid zip archive") from exc

    def _validate_member(self, info: zipfile.ZipInfo) -> None:
        name = info.filename
        path = PurePosixPath(name)
        if path.is_absolute() or any(part in {"", ".", ".."} for part in path.parts):
            raise ValueError(f"unsafe archive path: {name!r}")
        mode = (info.external_attr >> 16) & 0o170000
        if mode == stat.S_IFLNK:
            raise ValueError(f"symbolic links are not allowed: {name!r}")
        if path.suffix.lower() not in ALLOWED_SUFFIXES:
            raise ValueError(f"unsupported file type: {name!r}")
        if info.file_size > self.settings.max_file_bytes:
            raise ValueError(f"file exceeds the size limit: {name!r}")

    def _find_claim_file(self, root: Path) -> Path:
        candidates = [path for path in root.rglob(MAX_CLAIM_JSON) if path.is_file()]
        if not candidates:
            raise ValueError("archive must contain a claim.json")
        if len(candidates) > 1:
            raise ValueError("archive must contain exactly one claim.json")
        return candidates[0]

    def _select_record(self, claim_file: Path, claim_id: str | None) -> tuple[str, dict]:
        raw = json.loads(claim_file.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            records = [item for item in raw if isinstance(item, dict)]
            if claim_id is None:
                raise ValueError("claim_id is required when claim.json is a list")
            matches = [item for item in records if item.get("claim_id") == claim_id]
            if len(matches) != 1:
                raise ValueError(f"expected exactly one claim with ID {claim_id!r}")
            return claim_id, matches[0]
        if not isinstance(raw, dict):
            raise ValueError("claim.json must contain an object or a list")
        resolved = claim_id or raw.get("claim_id")
        if resolved != raw.get("claim_id"):
            raise ValueError("claim ID does not match the uploaded claim")
        if not isinstance(resolved, str) or not resolved.strip():
            raise ValueError("claim_id is required")
        return resolved, raw

    def _validate_attachments(self, claim_file: Path, record: dict, root: Path) -> None:
        base = claim_file.parent
        for ref in _attachment_refs(record):
            if Path(ref).is_absolute():
                raise ValueError(f"attachment paths must be relative: {ref!r}")
            resolved = (base / ref).resolve()
            if not resolved.is_relative_to(root):
                raise ValueError(f"attachment escapes the archive: {ref!r}")
