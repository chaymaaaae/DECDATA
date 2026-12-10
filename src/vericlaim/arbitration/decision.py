"""Deterministic arbitration from the EvidenceStore alone."""

from decimal import Decimal

from ..risk.fraud import REVIEW_THRESHOLD


def decide(store: dict) -> dict:
    entries = {entry["evidence_id"]: entry for entry in store["evidences"]}
    fraud = store["fraud"]
    issues = store["consistency"].get("issue_details", [])
    estimate_issues = [issue for issue in issues if issue.get("kind") == "pdf"]

    def check(clause, name):
        return entries.get(clause, {}).get("attributes", {}).get("checks", {}).get(name, {})

    def result(decision, route, explanation, support, *, eligible=None, risk=None, next_steps=()):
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
            "issues": issues, "next_steps": list(next_steps),
        }

    c01, c02, c03, c04, c05 = (f"ev-contract-c-0{i}" for i in range(1, 6))
    findings = fraud.get("findings", [])
    material = check(c04, "material_contradiction")
    if findings and (material.get("status") == "met" or fraud["score"] >= REVIEW_THRESHOLD):
        clause_refs = [key for key in (c01, c04) if key in entries]
        evidence_refs = [key for finding in findings for key in finding["evidence_ids"]]
        return result("undetermined", "fraud_review",
                      "Review the material discrepancies; they do not establish fraud. " + " ".join(fraud["signals"]),
                      clause_refs + evidence_refs, risk="high",
                      next_steps=("Verify the conflicting facts against the cited sources before deciding coverage.",))

    if any(issue.get("kind") == "contract" for issue in issues):
        context = [key for key, entry in entries.items() if entry.get("attributes", {}).get("clause_id")]
        return result("undetermined", "human_review", "The applicable contract terms could not be fully verified.",
                      ["ev-form-policy-id", *context],
                      next_steps=("Verify the applicable version and review any missing or unsupported clauses.",))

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
    if (not findings and not estimate_issues and len(amounts) == 1 and deductible.get("status") == "met"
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
    if len(amounts) > 1:
        return result("undetermined", "human_review", "More than one repair estimate was extracted.",
                      [entry["evidence_id"] for entry in amounts],
                      next_steps=("Identify which estimate applies to this incident before deciding coverage.",))
    if estimate_issues or requirement.get("status") == "unknown":
        steps = []
        if estimate_issues or not amounts:
            steps.append("Provide a readable, complete repair estimate with its reference, date, repair zones, and total.")
        if "ev-form-incident-description" not in entries:
            steps.append("Provide the incident description.")
        support = [key for key in ("ev-form-policy-id", "ev-form-incident-type", c03) if key in entries]
        support.extend(requirement.get("evidence_ids", []))
        return result("undetermined", "human_review", "The repair estimate or incident description could not be verified.",
                      support, next_steps=steps)
    steps = []
    if any(issue.get("kind") == "policy" for issue in issues):
        steps.append("Verify the policy ID and obtain its complete terms.")
    if any(issue.get("kind") == "contract" for issue in issues):
        steps.append("Verify the applicable contract and retrieve the missing clauses.")
    return result("undetermined", "human_review", "Available evidence does not establish a coverage outcome.",
                  [key for key in ("ev-form-policy-id", "ev-form-incident-type", c01, c02) if key in entries],
                  next_steps=steps or ["Verify the incident details and their consistency with the documented damage."])
