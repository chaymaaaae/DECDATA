"""Phase 2 orchestration: extract evidence without applying coverage rules."""

from pathlib import Path

from .evidence import Issue, build_store
from .extractors import estimate, form
from .extractors.image import ImageExtractor
from .intake import load_claim


def run_extraction(source: Path, claim_id: str | None, *, schema_path: Path,
                   images: ImageExtractor) -> dict:
    claim = load_claim(source, claim_id)
    entries = form.extract(claim)
    issues = []
    seen = set()
    document_count = 0
    for attachment in claim.attachments:
        ref = attachment.source_ref or f"attachment {attachment.index}"
        if attachment.kind == "unsupported":
            issues.append(Issue("invalid_input", ref, "unsupported or invalid attachment"))
            continue
        key = attachment.path.resolve()
        if key in seen:
            continue
        seen.add(key)
        if not attachment.path.is_file():
            issues.append(Issue("invalid_input", ref, "attachment is missing or not a file"))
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
        issues.extend(errors)
    for kind, label in (("pdf", "repair estimate"), ("image", "damage image")):
        if not any(attachment.kind == kind for attachment in claim.attachments):
            issues.append(Issue("invalid_input", label, "no attachment supplied"))
    return build_store(claim.claim_id, entries, issues, schema_path)
