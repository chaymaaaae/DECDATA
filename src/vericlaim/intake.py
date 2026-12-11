"""Normalize the standalone demo and synthetic batch claim formats."""

import json
import math
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
IMAGE_EXTENSIONS = PHOTO_EXTENSIONS | {".svg"}
DOCUMENT_EXTENSIONS = {".txt", ".pdf"}


@dataclass(frozen=True)
class Attachment:
    index: int
    path: Path
    source_ref: str
    kind: str
    category: str = ""


@dataclass(frozen=True)
class Claim:
    claim_id: str
    form_ref: str
    fields: dict[str, tuple[object, str]]
    attachments: tuple[Attachment, ...]


def load_claim(source: Path, claim_id: str | None = None) -> Claim:
    raw = json.loads(source.read_text(encoding="utf-8"))
    prefix = ""
    if isinstance(raw, list):
        if claim_id is None:
            raise ValueError("--claim-id is required for a claim batch")
        matches = [(i, x) for i, x in enumerate(raw) if isinstance(x, dict) and x.get("claim_id") == claim_id]
        if len(matches) != 1:
            raise ValueError(f"expected exactly one claim with ID {claim_id!r}")
        index, raw = matches[0]
        prefix = f"/{index}"
    if not isinstance(raw, dict) or not isinstance(raw.get("claim_id"), str) or not raw["claim_id"].strip():
        raise ValueError("claim_id is required")
    if claim_id is not None and raw["claim_id"] != claim_id:
        raise ValueError(f"claim ID does not match {claim_id!r}")
    if raw.get("domain", "auto") != "auto":
        raise ValueError("only auto claims are supported")
    incident = raw.get("incident")
    if not isinstance(incident, dict):
        raise ValueError("incident is required")
    incident_date = incident.get("date")
    if not isinstance(incident_date, str) or date.fromisoformat(incident_date).isoformat() != incident_date:
        raise ValueError("incident.date must be YYYY-MM-DD")
    policy = raw.get("policy")
    policy_id = raw.get("policy_id") if "policy_id" in raw else policy.get("policy_id") if isinstance(policy, dict) else None
    if not isinstance(policy_id, str) or not policy_id.strip():
        raise ValueError("policy_id is required")
    fields = {
        "policy_id": (policy_id, "/policy_id" if "policy_id" in raw else "/policy/policy_id"),
        "incident_date": (incident_date, "/incident/date"),
    }
    for name, key in (("incident_type", "type"), ("description", "description"), ("location", "location")):
        if key in incident:
            value = incident[key]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"incident.{key} must be nonempty text")
            fields[name] = (value, f"/incident/{key}")
    if not {"incident_type", "description"}.intersection(fields):
        raise ValueError("incident type or description is required")
    if "estimated_amount_eur" in raw or "estimated_amount_eur" in incident:
        top_level = "estimated_amount_eur" in raw
        amount = (raw if top_level else incident)["estimated_amount_eur"]
        if type(amount) not in (int, float) or amount < 0 or not math.isfinite(amount):
            raise ValueError("estimated_amount_eur must be a nonnegative number")
        fields["declared_amount_eur"] = (amount, ("" if top_level else "/incident") + "/estimated_amount_eur")
    if isinstance(raw.get("declared_at"), str):
        fields["declared_at"] = (raw["declared_at"], "/declared_at")

    attachments = []
    items = raw.get("attachments", [])
    if not isinstance(items, list):
        raise ValueError("attachments must be a list")
    for i, item in enumerate(items, start=1):
        ref = item.get("path") if isinstance(item, dict) else item
        if not isinstance(ref, str) or not ref.strip():
            attachments.append(Attachment(i, source.parent, "", "unsupported"))
            continue
        path = source.parent / ref
        suffix = path.suffix.lower()
        kind = "image" if suffix in IMAGE_EXTENSIONS else "pdf" if suffix in DOCUMENT_EXTENSIONS else "unsupported"
        category = ""
        if isinstance(item, dict):
            declared_type = item.get("type")
            if item.get("category") in {"policy", "repair_estimate", "accident_report", "damage_photo", "supporting_document"}:
                category = item["category"]
            if declared_type == "document" and suffix in DOCUMENT_EXTENSIONS | PHOTO_EXTENSIONS:
                kind = "pdf"  # EvidenceStore's established document source type.
            elif declared_type != kind:
                kind = "unsupported"
        if not category:
            category = "damage_photo" if kind == "image" else "repair_estimate" if kind == "pdf" else "supporting_document"
        attachments.append(Attachment(i, path, ref, kind, category))
    return Claim(raw["claim_id"], f"{source.name}#{prefix}", fields, tuple(attachments))
