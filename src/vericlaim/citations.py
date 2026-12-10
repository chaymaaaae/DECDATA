"""Publication guard for deterministic decision statements and evidence IDs."""

from .decision import decide

SUPPORT = {
    "collision_coverage_listed": {"ev-policy-coverage"},
    "policy_active_on_incident_date": {"ev-form-incident-date", "ev-policy-effective-dates"},
    "damage_consistent_with_event": {"ev-form-incident-description", "ev-pdf-estimate-zones"},
    "mechanical_failure_without_collision": {"ev-form-incident-type", "ev-form-incident-description"},
    "deductible_available": {"ev-policy-deductible", "ev-pdf-estimate-amount"},
}


def validate_citations(result: dict, store: dict) -> None:
    entries = {entry["evidence_id"]: entry for entry in store["evidences"]}

    def require(ids):
        if not isinstance(ids, list) or any(not isinstance(key, str) or key not in entries for key in ids):
            raise ValueError("citation_invalid: an evidence reference does not exist")

    require(result.get("citations"))
    if not result["citations"]:
        raise ValueError("citation_invalid: decision has no supporting evidence")
    for entry in entries.values():
        attrs = entry.get("attributes", {})
        if "clause_id" in attrs:
            if entry["source_type"] != "contract" or not entry.get("source_ref", "").endswith("#" + attrs["clause_id"]):
                raise ValueError("citation_invalid: contract clause has no matching source reference")
        for name, check in attrs.get("checks", {}).items():
            ids = check.get("evidence_ids")
            require(ids)
            if name in SUPPORT and check.get("status") in {"met", "not_met"} and set(ids) != SUPPORT[name]:
                raise ValueError(f"citation_invalid: unrelated evidence for {name}")
    for finding in store["fraud"].get("findings", []):
        require(finding.get("evidence_ids"))
    # Only publish the statements, amount, and supporting IDs derived by the rule
    # engine. An existing but unrelated citation cannot substitute for one of them.
    if result != decide(store):
        raise ValueError("citation_invalid: outcome, explanation, or citations do not match the evidence-backed rules")
