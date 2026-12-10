"""Compare comparable observations; missing data is not a contradiction."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Finding:
    code: str
    explanation: str
    evidence_ids: tuple[str, str]


def audit(entries: list[dict]) -> list[Finding]:
    facts = {entry["evidence_id"]: entry for entry in entries if entry["confidence"] >= 0.8}

    def value(evidence_id, field):
        return facts.get(evidence_id, {}).get("attributes", {}).get(field)

    findings = []
    # The supplied repair estimate is collision evidence. Do not compare its total
    # to an engine-only mechanical-failure declaration as if they were like for like.
    if value("ev-form-incident-type", "incident_type") != "collision":
        return findings
    # Extractors use a numeric suffix for additional estimates. Do not score one
    # arbitrarily until a reviewer can establish which document applies.
    if any(entry["evidence_id"].startswith(("ev-pdf-estimate-amount-", "ev-pdf-estimate-date-")) for entry in entries):
        return findings

    incident = value("ev-form-incident-date", "incident_date")
    estimate = value("ev-pdf-estimate-date", "estimate_date")
    if incident and estimate and date.fromisoformat(estimate) < date.fromisoformat(incident):
        findings.append(Finding("estimate_predates_incident", f"Estimate date {estimate} precedes incident date {incident}.",
                                ("ev-form-incident-date", "ev-pdf-estimate-date")))

    declared = value("ev-form-declared-amount", "declared_amount_eur")
    documented = value("ev-pdf-estimate-amount", "amount_eur")
    if declared is not None and documented is not None:
        gap = abs(Decimal(str(declared)) - Decimal(str(documented)))
        if gap > 500 and gap > Decimal(str(documented)) * Decimal("0.30"):
            findings.append(Finding("repair_amount_discrepancy",
                                    f"Declared {declared:g} EUR differs from the documented {documented:g} EUR.",
                                    ("ev-form-declared-amount", "ev-pdf-estimate-amount")))

    zones = value("ev-pdf-estimate-zones", "zones") or []
    for photo in facts.values():
        attrs = photo.get("attributes", {})
        # No detector output or view-limited SVG observation qualifies as a verified
        # negative. Compare only an explicit, full view of the same quoted zone.
        if (photo["source_type"] == "image" and attrs.get("zone") in zones
                and attrs.get("zone_fully_visible") is True and attrs.get("damage_visible") is False):
            findings.append(Finding("damage_conflict", f"A full view reports no visible damage in quoted zone {attrs['zone']}.",
                                    (photo["evidence_id"], "ev-pdf-estimate-zones")))
            break
    return findings
