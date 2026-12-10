"""Extract claim evidence and optionally enrich it with policy checks."""

from dataclasses import replace
from pathlib import Path

from .arbitration.citations import validate_citations
from .arbitration.decision import decide
from .contracts.policy import assess_policy
from .evidence import Issue, build_store
from .extractors import estimate, form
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
        if attachment.kind == "pdf":
            document_count += 1
            found, errors = estimate.extract(attachment, "" if document_count == 1 else f"-{document_count}")
        else:
            found, errors = images.extract(attachment)
        known_ids = {entry["evidence_id"] for entry in entries}
        for entry in found:
            if entry["evidence_id"] in known_ids:
                entry["evidence_id"] += f"-attachment-{attachment.index}"
            entries.append(entry)
            known_ids.add(entry["evidence_id"])
        issues.extend(replace(issue, kind=attachment.kind) for issue in errors)
    for kind, label in (("pdf", "repair estimate"), ("image", "damage image")):
        if not any(attachment.kind == kind for attachment in claim.attachments):
            issues.append(Issue("invalid_input", label, "no attachment supplied", kind))
    if policies_path is not None and contract_path is not None:
        findings = consistency.audit(entries)
        ids = tuple(dict.fromkeys(key for finding in findings for key in finding.evidence_ids))
        facts, policy_issues = assess_policy(entries, policies_path, contract_path, source_root=source.parent,
                                            contradictions=ids)
        entries.extend(facts)
        issues.extend(policy_issues)
        return build_store(claim.claim_id, entries, issues, schema_path, fraud=fraud.score(findings))
    return build_store(claim.claim_id, entries, issues, schema_path)


def run_decision(store: dict) -> dict:
    """Arbitrate a schema-validated store without opening source files."""
    result = decide(store)
    validate_citations(result, store)
    return result
