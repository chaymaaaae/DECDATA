"""Transparent prototype scoring; the score is not a fraud probability."""

from .consistency import Finding

WEIGHTS = {"estimate_predates_incident": 0.40, "repair_amount_discrepancy": 0.35, "damage_conflict": 0.30}
REVIEW_THRESHOLD = 0.60


def score(findings: list[Finding]) -> dict:
    details = [
        {"code": finding.code, "explanation": finding.explanation,
         "evidence_ids": list(finding.evidence_ids), "weight": WEIGHTS[finding.code]}
        for finding in findings
    ]
    return {"score": min(1.0, round(sum(detail["weight"] for detail in details), 2)),
            "signals": [detail["explanation"] for detail in details], "findings": details}
