"""Retrieve synthetic policy clauses and attach explainable condition checks."""

import json
import math
import re
from datetime import date
from os.path import relpath
from pathlib import Path

from ..evidence import Issue, item
from .retrieval.corpus import load_clauses, resolve_contract
from .retrieval.search import ClauseIndex

# The deterministic rules below implement these terms, not arbitrary rewrites
# that happen to reuse the same clause IDs. Ignore whitespace-only edits.
RULE_TEXT = {
    "C-01": "Collision damage is covered when the incident occurs between the policy effective dates and the reported damage is consistent with the declared event.",
    "C-02": "Mechanical failure without an insured collision is excluded from `collision_damage` coverage.",
    "C-03": "The claimant must provide a description of the incident and reasonable evidence of the damage. Missing evidence does not prove fraud; it requires human review.",
    "C-04": "Material contradictions between the declared date, the damage description, the repair estimate and available history require a fraud review. A fraud signal is not, by itself, proof of fraud.",
    "C-05": "When a covered claim is accepted, the deductible stated in the policy is subtracted from the eligible repair amount.",
}


def _check(status: str, *facts: dict | None) -> dict:
    return {"status": status, "evidence_ids": [fact["evidence_id"] for fact in facts if fact is not None]}


def assess_policy(entries: list[dict], policies_path: Path, contract_path: Path,
                  *, source_root: Path, contradictions: tuple[str, ...] = (),
                  policy_override: dict | None = None, policy_sources: dict | None = None) -> tuple[list[dict], list[Issue]]:
    by_id = {entry["evidence_id"]: entry for entry in entries}
    policy_ref = relpath(policies_path, source_root)
    contract_ref = relpath(contract_path, source_root)

    def value(evidence_id, name):
        return by_id.get(evidence_id, {}).get("attributes", {}).get(name)

    policy_id = value("ev-form-policy-id", "policy_id")
    facts, issues = [], []
    try:
        records = json.loads(policies_path.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            raise ValueError("policy dataset must be a list")
        matches = [(i, row) for i, row in enumerate(records)
                   if isinstance(row, dict) and row.get("policy_id") == policy_id]
        if len(matches) != 1:
            reason = "not found" if not matches else "not unique"
            return facts, [Issue("needs_human_review", policy_ref, f"policy {policy_id!r} {reason}", "policy")]
        else:
            i, row = matches[0]
            if policy_override is not None:
                # Once a policy document is supplied, its extracted terms are the
                # decision input. Missing terms stay missing and cause review;
                # silently filling them from policies.json would hide extraction
                # failures and make the uploaded evidence non-authoritative.
                row = {**row, **{key: policy_override.get(key) for key in {
                    "coverage", "effective_from", "effective_to", "deductible_eur"}}}

            def source_for(field: str, fallback: str) -> str:
                return (policy_sources or {}).get(field, fallback)

            coverage = row.get("coverage")
            if isinstance(coverage, list) and all(isinstance(term, str) for term in coverage):
                facts.append(item("ev-policy-coverage", "contract", source_for("coverage", f"{policy_ref}#/{i}/coverage"),
                                  f"Policy {policy_id} lists: {', '.join(coverage) or 'no coverage'}.",
                                  {"policy_id": policy_id, "coverage": coverage}))
            start, end = row.get("effective_from"), row.get("effective_to")
            try:
                if date.fromisoformat(start).isoformat() != start or date.fromisoformat(end).isoformat() != end or start > end:
                    raise ValueError
            except (TypeError, ValueError):
                pass
            else:
                facts.append(item("ev-policy-effective-dates", "contract", source_for("effective_dates", f"{policy_ref}#/{i}"),
                                  f"Policy {policy_id} is effective from {start} to {end}.",
                                  {"policy_id": policy_id, "effective_from": start, "effective_to": end}))
            deductible = row.get("deductible_eur")
            if type(deductible) in (int, float) and math.isfinite(deductible) and deductible >= 0:
                facts.append(item("ev-policy-deductible", "contract", source_for("deductible_eur", f"{policy_ref}#/{i}/deductible_eur"),
                                  f"Policy {policy_id} specifies a deductible of {deductible} EUR.",
                                  {"policy_id": policy_id, "deductible_eur": deductible}))
            if len(facts) != 3:
                issues.append(Issue("extraction_failed", policy_ref, "policy record has missing or invalid fields", "policy"))
    except (OSError, ValueError) as exc:
        return facts, [Issue("extraction_failed", policy_ref, f"cannot read policy records: {exc}", "policy")]

    by_id.update({entry["evidence_id"]: entry for entry in facts})
    try:
        binding = (row["contract"] or {}) if "contract" in row else None
        contract = resolve_contract(binding, contract_path)
        contract_ref = relpath(contract.path, source_root)
        clauses = load_clauses(contract)
    except (OSError, ValueError) as exc:
        return facts, issues + [Issue("extraction_failed", contract_ref, f"cannot read contract clauses: {exc}", "contract")]

    index = ClauseIndex(clauses)
    event = value("ev-form-incident-type", "incident_type")
    description = (value("ev-form-incident-description", "description") or "").casefold()
    query = f"{(event or '').replace('_', ' ')} {description} coverage exclusion deductible"
    ranked = {hit.clause.clause_id: (rank, hit.score)
              for rank, hit in enumerate(index.search(query), 1)}
    unmodeled = {clause.clause_id for clause in clauses
                 if " ".join(clause.text.split()) != RULE_TEXT.get(clause.clause_id)}
    emitted = set()

    def add_clause(clause_id, checks=None):
        if clause_id in emitted:
            return
        clause = index.get(clause_id)
        if clause is None:
            issues.append(Issue("extraction_failed", contract_ref, f"clause {clause_id} missing or empty", "contract"))
            return
        attrs = {"clause_id": clause_id, "contract_version": clause.contract.version,
                 "title": clause.title, "rule_supported": clause_id not in unmodeled}
        if clause_id in ranked:
            attrs["retrieval_rank"], attrs["retrieval_score"] = ranked[clause_id]
        if checks is not None and attrs["rule_supported"]:
            attrs["checks"] = checks
        facts.append(item(f"ev-contract-{clause_id.lower()}", "contract", f"{contract_ref}#{clause_id}",
                          clause.text, attrs))
        emitted.add(clause_id)

    event_fact = by_id.get("ev-form-incident-type")
    description_fact = by_id.get("ev-form-incident-description")
    amount = by_id.get("ev-pdf-estimate-amount")
    zones = by_id.get("ev-pdf-estimate-zones")
    zone_names = set(zones["attributes"]["zones"]) if zones else set()
    # These narrow matches cover the synthetic vocabulary. Unrecognized descriptions
    # and zones remain unknown; detectors do not establish an impact's direction.
    direction = set(re.findall(r"\b(left|right|front|rear)\b", description))
    if "lateral" in description and not direction:
        damage_match = any({"left", "right"}.intersection(zone.split("_")) for zone in zone_names)
    else:
        damage_match = any(direction and direction <= set(zone.split("_")) for zone in zone_names)

    if event == "mechanical_failure":
        no_collision = bool(re.search(r"\b(?:without (?:an? )?|no )(?:insured )?collision\b", description))
        add_clause("C-02", {"mechanical_failure_without_collision": _check(
            "met" if no_collision else "unknown", event_fact, description_fact)})
        if not no_collision:
            issues.append(Issue("needs_human_review", contract_ref, "mechanical failure exclusion is unverified"))
    elif event == "collision":
        coverage = value("ev-policy-coverage", "coverage")
        incident, start, end = (value("ev-form-incident-date", "incident_date"),
                                value("ev-policy-effective-dates", "effective_from"),
                                value("ev-policy-effective-dates", "effective_to"))
        listed = "unknown" if coverage is None else "met" if "collision_damage" in coverage else "not_met"
        active = "unknown" if not (start and end and incident) else "met" if start <= incident <= end else "not_met"
        add_clause("C-01", {
            "collision_coverage_listed": _check(listed, by_id.get("ev-policy-coverage")),
            "policy_active_on_incident_date": _check(active, by_id.get("ev-form-incident-date"),
                                                     by_id.get("ev-policy-effective-dates")),
            "damage_consistent_with_event": _check("met" if damage_match else "unknown", description_fact, zones),
        })
        if not damage_match:
            issues.append(Issue("needs_human_review", contract_ref, "damage consistency with the incident is unverified"))
        if listed == active == "met" and damage_match and description_fact and amount:
            deductible_fact = by_id.get("ev-policy-deductible")
            add_clause("C-05", {"deductible_available": _check(
                "met" if deductible_fact else "unknown", deductible_fact, amount)})
    else:
        issues.append(Issue("needs_human_review", contract_ref, "incident type has no applicable automated policy rule"))

    if not description_fact or not amount:
        add_clause("C-03", {"incident_description_and_repair_evidence": _check("unknown", description_fact, amount)})
        issues.append(Issue("needs_human_review", contract_ref, "incident description or usable repair amount is missing"))
    if contradictions:
        add_clause("C-04", {"material_contradiction": _check("met", *(by_id[key] for key in contradictions))})
    if event == "collision":
        # An exclusion/evidence requirement cannot be assumed absent just because
        # it did not rank, or because the claim otherwise looks complete.
        for required in ("C-02", "C-03"):
            if not index.get(required):
                add_clause(required)
    for clause_id in sorted(unmodeled, key=lambda key: (ranked.get(key, (math.inf,))[0], key)):
        add_clause(clause_id)
        issues.append(Issue("needs_human_review", contract_ref, f"clause {clause_id} requires interpretation", "contract"))
    # Expand exact cross-references after rule-backed evidence has been emitted.
    pending = sorted(emitted)
    visited = set()
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        clause = index.get(key)
        if clause:
            pending.extend(clause.references)
        if key not in emitted:
            add_clause(key)
    return facts, issues
