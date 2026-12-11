import io
from pathlib import Path

from PIL import Image

from vericlaim.api.service import ClaimService, Settings
from vericlaim.explain import GrokExplainer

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


def test_draft_accepts_policy_document_without_shadowing_extractor():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    policy = (
        "Policy ID: POL-SYN-AUTO-001\n"
        "Effective from: 2026-01-01\n"
        "Effective to: 2026-12-31\n"
        "Coverage: Collision damage\n"
        "Deductible: 300 EUR\n"
    ).encode()

    updated = claim_service.add_draft_document(draft["draft_id"], "policy.txt", "policy", policy)

    assert updated["documents"][0]["category"] == "policy"
    assert "ev-doc-policy-policy-id-1" in updated["documents"][0]["evidence_ids"]


def test_draft_reports_mismatch_without_overwriting_form_value():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    accident_report = (
        "Policy ID: POL-SYN-AUTO-001\n"
        "Incident date: 2026-11-18\n"
        "Incident type: Collision\n"
        "Incident description\nLateral impact while parking.\n"
        "Declared amount: 1850 EUR\n"
    ).encode()

    updated = claim_service.add_draft_document(
        draft["draft_id"], "accident-report.txt", "accident_report", accident_report
    )

    assert updated["fields"]["incident_date"] == "2026-11-17"
    assert len(updated["mismatches"]) == 1
    mismatch = updated["mismatches"][0]
    assert mismatch["field"] == "incident_date"
    assert mismatch["form_value"] == "2026-11-17"
    assert mismatch["document_value"] == "2026-11-18"
    assert mismatch["form_source"].endswith("#/incident_date")
    assert mismatch["document_source"].startswith("accident-report.txt#")
    assert any(issue["code"] == "consistency_mismatch" for issue in updated["issues"])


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


def test_human_review_confirmation_creates_case_with_document_copy():
    claim_service = service()
    draft = claim_service.create_draft(fields())
    claim_service.add_draft_document(
        draft["draft_id"], "accident-report.txt", "accident_report",
        ("Policy ID: POL-SYN-AUTO-001\nIncident date: 2026-11-18\n"
         "Incident type: Collision\nIncident description\nLateral impact.\n"
         "Declared amount: 1850 EUR\n").encode(),
    )

    result = claim_service.confirm_draft(draft["draft_id"])

    assert result["decision"]["route"] == "human_review"
    assert result["review_case_id"].startswith("HRC-")
    review_case = claim_service.review_case(result["review_case_id"])
    assert review_case["documents"][0]["filename"] == "accident-report.txt"
    assert review_case["grok_explanation"] is None
    document_id = review_case["documents"][0]["document_id"]
    assert claim_service.review_document(result["review_case_id"], document_id).is_file()


def test_grok_explainer_is_optional_without_a_key():
    explanation = GrokExplainer(api_key="").explain({"decision": {}, "evidence_store": {}, "claim": {}})

    assert explanation["available"] is False
    assert "GEMINI_API_KEY" in explanation["message"]


def test_grok_explainer_parses_structured_response(monkeypatch):
    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def read(self):
            return b'{"candidates":[{"content":{"parts":[{"text":"{\\"summary\\":\\"Review the date.\\",\\"why_review\\":[],\\"reviewer_checklist\\":[],\\"evidence_ids\\":[]}"}]}}]}'

    monkeypatch.setattr("vericlaim.explain.urllib.request.urlopen", lambda request, timeout: Response())
    explanation = GrokExplainer(api_key="test-key", model="test-model", base_url="https://generativelanguage.googleapis.com/v1beta").explain(
        {"decision": {}, "evidence_store": {}, "claim": {}}
    )

    assert explanation["available"] is True
    assert explanation["summary"] == "Review the date."
    assert explanation["model"] == "test-model"
