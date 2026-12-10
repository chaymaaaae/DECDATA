"""Deterministic arbitration from the EvidenceStore alone."""

from decimal import Decimal

from .fraud import REVIEW_THRESHOLD


def decide(store: dict) -> dict:
    entries = {entry["evidence_id"]: entry for entry in store["evidences"]}
    fraud = store["fraud"]

    def check(clause, name):
        return entries.get(clause, {}).get("attributes", {}).get("checks", {}).get(name, {})

    def result(decision, route, explanation, support, *, eligible=None, risk=None):
        citations = list(dict.fromkeys(support))
        review = route != "automatic"
        return {
            "claim_id": store["claim_id"], "decision": decision, "route": route,
            "fraud_score": fraud["score"], "fraud_signals": fraud["signals"],
            "fraud_risk": risk or ("unknown" if review else "low"),
            "eligible_amount_eur": eligible, "citations": citations,
            "clause_ids": [entries[key]["attributes"]["clause_id"] for key in citations
                           if key in entries and "clause_id" in entries[key].get("attributes", {})],
            # For review the coverage outcome is unresolved; no coverage confidence is assigned.
            "confidence": 0.0 if review else min(entries.get(key, {}).get("confidence", 0.0) for key in citations),
            "needs_human_review": review, "explanation": explanation,
        }

    c01, c02, c03, c04, c05 = (f"ev-contract-c-0{i}" for i in range(1, 6))
    findings = fraud.get("findings", [])
    material = check(c04, "material_contradiction")
    if findings and (material.get("status") == "met" or fraud["score"] >= REVIEW_THRESHOLD):
        clause_refs = [key for key in (c01, c04) if key in entries]
        evidence_refs = [key for finding in findings for key in finding["evidence_ids"]]
        return result("undetermined", "fraud_review",
                      "Review the material discrepancies; they do not establish fraud. " + " ".join(fraud["signals"]),
                      clause_refs + evidence_refs, risk="high")

    exclusion = check(c02, "mechanical_failure_without_collision")
    if not findings and exclusion.get("status") == "met" and "ev-policy-coverage" in entries:
        return result("not_covered", "automatic", "Mechanical failure without an insured collision is excluded.",
                      [c02, "ev-policy-coverage", *exclusion["evidence_ids"]])

    for name, reason in (
        ("collision_coverage_listed", "The referenced policy does not list collision coverage."),
        ("policy_active_on_incident_date", "The incident falls outside the referenced policy's effective dates."),
    ):
        condition = check(c01, name)
        if not findings and condition.get("status") == "not_met":
            return result("not_covered", "automatic", reason, [c01, *condition["evidence_ids"]])

    conditions = [check(c01, name) for name in ("collision_coverage_listed", "policy_active_on_incident_date",
                                                "damage_consistent_with_event")]
    deductible = check(c05, "deductible_available")
    amounts = [entry for key, entry in entries.items() if key.startswith("ev-pdf-estimate-amount")]
    if (not findings and len(amounts) == 1 and deductible.get("status") == "met"
            and all(condition.get("status") == "met" for condition in conditions)):
        amount = Decimal(str(amounts[0]["attributes"]["amount_eur"]))
        excess = Decimal(str(entries["ev-policy-deductible"]["attributes"]["deductible_eur"]))
        eligible = max(Decimal(0), amount - excess)
        return result("covered", "automatic",
                      f"Collision conditions are met: {amount:g} EUR estimate less {excess:g} EUR deductible, "
                      f"with {eligible:g} EUR eligible.",
                      [c01, c05, "ev-form-incident-type", "ev-form-policy-id",
                       *(key for condition in conditions for key in condition["evidence_ids"]),
                       *deductible["evidence_ids"]], eligible=float(eligible))

    requirement = check(c03, "incident_description_and_repair_evidence")
    if requirement.get("status") == "unknown":
        return result("undetermined", "human_review", "Verify the missing incident description or usable repair estimate.",
                      [c03, "ev-form-policy-id", *requirement["evidence_ids"]])
    if len(amounts) > 1:
        return result("undetermined", "human_review", "Identify the applicable repair estimate before deciding coverage.",
                      [entry["evidence_id"] for entry in amounts])
    return result("undetermined", "human_review", "Available evidence does not establish a coverage outcome.",
                  [key for key in ("ev-form-policy-id", "ev-form-incident-type", c01, c02) if key in entries])
