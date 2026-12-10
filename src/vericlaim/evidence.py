"""Build evidence against the repository's JSON Schema."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from jsonschema import Draft202012Validator


def item(evidence_id, source_type, source_ref, claim, attributes, confidence=1.0):
    return dict(evidence_id=evidence_id, source_type=source_type, source_ref=source_ref,
                claim=claim, attributes=attributes, confidence=confidence)


@dataclass(frozen=True)
class Issue:
    code: str
    source: str
    detail: str
    kind: str = ""


def build_store(claim_id: str, entries: list[dict], issues: list[Issue], schema_path: Path,
                *, fraud: dict | None = None) -> dict:
    ids = [entry["evidence_id"] for entry in entries]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate evidence IDs")
    findings = fraud.get("findings", []) if fraud else []
    store = {
        "claim_id": claim_id,
        "domain": "auto",
        "evidences": entries,
        "fraud": fraud if fraud is not None else {"score": 0.0, "signals": []},
        "consistency": {
            "status": "inconsistent" if findings else "ambiguous" if issues else "consistent",
            "issue_details": [asdict(issue) for issue in issues],
            "issues": [f"{issue.code}: {issue.source}: {issue.detail}" for issue in issues] + [
                f"{f['code']}: {f['explanation']} ({', '.join(f['evidence_ids'])})" for f in findings
            ],
        },
    }
    Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(store)
    return store
