"""Extract claim evidence and optionally enrich it with policy checks."""

from dataclasses import replace
from pathlib import Path

from .arbitration.citations import validate_citations
from .arbitration.decision import decide
from .contracts.policy import assess_policy
from .evidence import Issue, build_store
from .extractors import document, estimate, form
from .extractors.image import ImageExtractor
from .intake import load_claim
from .risk import consistency, fraud


def run_extraction(source: Path, claim_id: str | None, *, schema_path: Path,
                   images: ImageExtractor, policies_path: Path | None = None,
                   contract_path: Path | None = None) -> dict:
    if (policies_path is None) != (contract_path is None):
        raise ValueError("policy records and a contract must be provided together")
    claim = load_claim(source, claim_id)
    entries = form.extract(claim)
    issues = []
    seen = set()
    document_count = 0
    for attachment in claim.attachments:
        ref = attachment.source_ref or f"attachment {attachment.index}"
        if attachment.kind == "unsupported":
            issues.append(Issue("invalid_input", ref, "unsupported or invalid attachment", "attachment"))
            continue
        key = attachment.path.resolve()
        if key in seen:
            continue
        seen.add(key)
        if not attachment.path.is_file():
            issues.append(Issue("invalid_input", ref, "attachment is missing or not a file", attachment.kind))
            continue
        if attachment.category == "repair_estimate":
            document_count += 1
            found, errors = estimate.extract(attachment, "" if document_count == 1 else f"-{document_count}")
        elif attachment.category in {"policy", "accident_report", "supporting_document"}:
            found, errors = document.extract(attachment, attachment.category, f"-{attachment.index}")
        else:
            found, errors = images.extract(attachment)
        known_ids = {entry["evidence_id"] for entry in entries}
        for entry in found:
            if entry["evidence_id"] in known_ids:
                entry["evidence_id"] += f"-attachment-{attachment.index}"
            entries.append(entry)
            known_ids.add(entry["evidence_id"])
        issues.extend(replace(issue, kind=attachment.kind) for issue in errors)
    required_attachments = (
        ("repair_estimate", "repair estimate", "pdf"),
        ("damage_photo", "damage image", "image"),
    )
    for category, label, kind in required_attachments:
        if not any(attachment.category == category for attachment in claim.attachments):
            issues.append(Issue("invalid_input", label, "no attachment supplied", kind))
    if policies_path is not None and contract_path is not None:
        findings = consistency.audit(entries)
        ids = tuple(dict.fromkeys(key for finding in findings for key in finding.evidence_ids))
        policy_override = {}
        policy_sources = {}
        policy_document_seen = any(attachment.category == "policy" for attachment in claim.attachments)
        for entry in entries:
            if entry.get("attributes", {}).get("document_category") != "policy":
                continue
            attrs = entry.get("attributes", {})
            for field in ("coverage", "effective_from", "effective_to", "deductible_eur"):
                if field in attrs:
                    policy_override[field] = attrs[field]
                    policy_sources[field] = entry.get("source_ref", "")
        if "effective_from" in policy_override and "effective_to" in policy_override:
            policy_sources["effective_dates"] = f"{policy_sources['effective_from']}|{policy_sources['effective_to']}"
        facts, policy_issues = assess_policy(entries, policies_path, contract_path, source_root=source.parent,
                                            contradictions=ids,
                                            policy_override=policy_override if policy_document_seen else None,
                                            policy_sources=policy_sources if policy_document_seen else None)
        entries.extend(facts)
        issues.extend(policy_issues)
        return build_store(claim.claim_id, entries, issues, schema_path, fraud=fraud.score(findings))
    return build_store(claim.claim_id, entries, issues, schema_path)


def run_decision(store: dict) -> dict:
    """Arbitrate a schema-validated store without opening source files."""
    result = decide(store)
    validate_citations(result, store)
    return result
