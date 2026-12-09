from ..evidence import item
from ..intake import Claim

FIELDS = {
    "policy_id": ("policy-id", "The claimant references policy {}."),
    "incident_date": ("incident-date", "The claimant reports an incident date of {}."),
    "incident_type": ("incident-type", "The claimant classifies the event as {}."),
    "description": ("incident-description", "The claimant describes: {}"),
    "declared_amount_eur": ("declared-amount", "The claimant reports an estimated repair amount of {} EUR."),
    "location": ("incident-location", "The claimant reports the incident location as {}."),
    "declared_at": ("declared-at", "The form records a report timestamp of {}."),
}


def extract(claim: Claim) -> list[dict]:
    return [
        item(f"ev-form-{FIELDS[key][0]}", "form", claim.form_ref + pointer,
             FIELDS[key][1].format(value), {key: value})
        for key, (value, pointer) in claim.fields.items()
    ]
