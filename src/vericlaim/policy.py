"""Retrieve synthetic policy clauses and attach explainable condition checks."""

import json
import math
import re
from datetime import date
from os.path import relpath
from pathlib import Path

from .evidence import Issue, item

CLAUSE_HEADING = re.compile(r"^## Clause (C-\d+) - [^\n]+$", re.MULTILINE)


def _clauses(text: str) -> dict[str, str]:
    headings = list(CLAUSE_HEADING.finditer(text))
    clauses = {}
    for i, heading in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        clause_id = heading[1]
        if clause_id in clauses:
            raise ValueError(f"duplicate clause {clause_id}")
        clauses[clause_id] = text[heading.end():end].strip()
    return clauses


def _check(status: str, *facts: dict | None) -> dict:
    return {"status": status, "evidence_ids": [fact["evidence_id"] for fact in facts if fact is not None]}


def assess_policy(entries: list[dict], policies_path: Path, contract_path: Path,
                  *, source_root: Path, contradictions: tuple[str, ...] = ()) -> tuple[list[dict], list[Issue]]:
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
            issues.append(Issue("needs_human_review", policy_ref, f"policy {policy_id!r} {reason}", "policy"))
        else:
            i, row = matches[0]
            coverage = row.get("coverage")
            if isinstance(coverage, list) and all(isinstance(term, str) for term in coverage):
                facts.append(item("ev-policy-coverage", "contract", f"{policy_ref}#/{i}/coverage",
                                  f"Policy {policy_id} lists: {', '.join(coverage) or 'no coverage'}.",
                                  {"policy_id": policy_id, "coverage": coverage}))
            start, end = row.get("effective_from"), row.get("effective_to")
            try:
                if date.fromisoformat(start).isoformat() != start or date.fromisoformat(end).isoformat() != end or start > end:
                    raise ValueError
            except (TypeError, ValueError):
                pass
            else:
                facts.append(item("ev-policy-effective-dates", "contract", f"{policy_ref}#/{i}",
                                  f"Policy {policy_id} is effective from {start} to {end}.",
                                  {"policy_id": policy_id, "effective_from": start, "effective_to": end}))
            deductible = row.get("deductible_eur")
            if type(deductible) in (int, float) and math.isfinite(deductible) and deductible >= 0:
                facts.append(item("ev-policy-deductible", "contract", f"{policy_ref}#/{i}/deductible_eur",
                                  f"Policy {policy_id} specifies a deductible of {deductible} EUR.",
                                  {"policy_id": policy_id, "deductible_eur": deductible}))
            if len(facts) != 3:
                issues.append(Issue("extraction_failed", policy_ref, "policy record has missing or invalid fields", "policy"))
    except (OSError, ValueError) as exc:
        issues.append(Issue("extraction_failed", policy_ref, f"cannot read policy records: {exc}", "policy"))

    by_id.update({entry["evidence_id"]: entry for entry in facts})
    try:
        clauses = _clauses(contract_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return facts, issues + [Issue("extraction_failed", contract_ref, f"cannot read contract clauses: {exc}", "contract")]

    def add_clause(clause_id, checks):
        if not clauses.get(clause_id):
            issues.append(Issue("extraction_failed", contract_ref, f"clause {clause_id} missing or empty", "contract"))
            return
        facts.append(item(f"ev-contract-{clause_id.lower()}", "contract", f"{contract_ref}#{clause_id}",
                          clauses[clause_id], {"clause_id": clause_id, "checks": checks}))

    event = value("ev-form-incident-type", "incident_type")
    description = (value("ev-form-incident-description", "description") or "").casefold()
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
    return facts, issues
