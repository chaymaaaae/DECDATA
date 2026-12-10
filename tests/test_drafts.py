import io
from pathlib import Path

from PIL import Image

from vericlaim.api.service import ClaimService, Settings

ROOT = Path(__file__).resolve().parents[1]


def service():
    return ClaimService(Settings.from_root(ROOT))


def fields():
    return {
        "claim_id": "CLM-DRAFT-001",
        "policy_id": "POL-SYN-AUTO-001",
        "incident_date": "2026-11-17",
        "incident_type": "collision",
        "description": "Lateral impact while parking.",
        "declared_amount_eur": 1850,
    }


def test_draft_accepts_individual_documents_and_returns_review_state():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    estimate = (ROOT / "data/sample-claim/repair-estimate.txt").read_bytes()
    updated = claim_service.add_draft_document(draft["draft_id"], "estimate.txt", "repair_estimate", estimate)
    assert updated["documents"][0]["category"] == "repair_estimate"
    assert "ev-pdf-estimate-amount-1" in updated["documents"][0]["evidence_ids"]


def test_draft_confirmation_reuses_existing_decision_pipeline():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    estimate = (ROOT / "data/sample-claim/repair-estimate.txt").read_bytes()
    claim_service.add_draft_document(draft["draft_id"], "estimate.txt", "repair_estimate", estimate)
    image_path = ROOT / "data/sample-claim/damage-left-side.svg"
    result = claim_service.add_draft_document(draft["draft_id"], image_path.name, "damage_photo", image_path.read_bytes())
    assert result["documents"][-1]["category"] == "damage_photo"
    confirmed = claim_service.confirm_draft(draft["draft_id"])
    assert confirmed["claim"]["claim_id"] == "CLM-DRAFT-001"
    assert confirmed["decision"]["decision"] == "covered"
    assert confirmed["decision"]["citations"]


def test_draft_rejects_unsupported_document_type():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    try:
        claim_service.add_draft_document(draft["draft_id"], "claim.exe", "supporting_document", b"no")
    except ValueError as exc:
        assert "unsupported file type" in str(exc)
    else:
        raise AssertionError("unsupported document should be rejected")


def test_draft_can_remove_an_uploaded_document():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    updated = claim_service.add_draft_document(draft["draft_id"], "estimate.txt", "repair_estimate",
                                               (ROOT / "data/sample-claim/repair-estimate.txt").read_bytes())
    document_id = updated["documents"][0]["document_id"]
    updated = claim_service.remove_draft_document(draft["draft_id"], document_id)
    assert updated["documents"] == []
    assert updated["evidences"]
