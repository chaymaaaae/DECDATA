import builtins
import json
from pathlib import Path

import pytest

from vericlaim.arbitration.citations import validate_citations
from vericlaim.extractors.image import ImageExtractor
from vericlaim.pipeline import run_decision, run_extraction
from vericlaim.risk.consistency import audit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/synthetic-dataset"
EXPECTED = json.loads((DATA / "expected-results.json").read_text())


def extract(claim_id):
    return run_extraction(DATA / "claims.json", claim_id,
                          schema_path=ROOT / "contracts/evidence-store.schema.json",
                          images=ImageExtractor(ROOT / "data/sample-claim"),
                          policies_path=DATA / "policies.json",
                          contract_path=DATA / "contracts/auto-policy-synthetic.md")


@pytest.mark.parametrize("expected", EXPECTED, ids=[row["claim_id"] for row in EXPECTED])
def test_expected_outcomes(expected):
    store = extract(expected["claim_id"])
    result = run_decision(store)
    assert result["decision"] == expected["coverage_decision"]
    assert result["route"] == expected["route"]
    assert result["fraud_risk"] == expected["fraud_risk"]
    assert set(expected["required_citations"]) <= set(result["clause_ids"])
    assert set(result["citations"]) <= {entry["evidence_id"] for entry in store["evidences"]}
    if expected["claim_id"] == "CLM-SYN-001":
        assert result["eligible_amount_eur"] == 1550
    elif expected["claim_id"] == "CLM-SYN-003":
        assert result["fraud_score"] == 0.75
        assert result["eligible_amount_eur"] is None
        assert store["consistency"]["status"] == "inconsistent"
        assert {"ev-form-incident-date", "ev-pdf-estimate-date", "ev-form-declared-amount",
                "ev-pdf-estimate-amount"} <= set(result["citations"])
    else:
        assert result["fraud_score"] == 0.0


def test_arbitration_does_not_open_files(monkeypatch):
    store = extract("CLM-SYN-001")

    def unavailable(*args, **kwargs):
        raise AssertionError("Raw files are unavailable during arbitration")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", unavailable)
        patch.setattr(builtins, "open", unavailable)
        result = run_decision(store)
    assert result["eligible_amount_eur"] == 1550


@pytest.mark.parametrize("replacement", ["ev-invented", "ev-image-left-side-damage"])
def test_rejects_missing_and_unsupported_citations(replacement):
    store = extract("CLM-SYN-001")
    result = run_decision(store)
    result["citations"][result["citations"].index("ev-policy-deductible")] = replacement
    with pytest.raises(ValueError, match="citation_invalid"):
        validate_citations(result, store)


@pytest.mark.parametrize("replacement", ["ev-invented", "ev-image-left-side-damage"])
def test_rejects_policy_check_with_missing_or_unrelated_evidence(replacement):
    store = extract("CLM-SYN-001")
    clause = next(entry for entry in store["evidences"] if entry["evidence_id"] == "ev-contract-c-05")
    clause["attributes"]["checks"]["deductible_available"]["evidence_ids"] = [replacement, "ev-pdf-estimate-amount"]
    with pytest.raises(ValueError, match="citation_invalid"):
        run_decision(store)


def test_image_contradiction_requires_explicit_reliable_same_zone_view():
    entries = extract("CLM-SYN-001")["evidences"]
    image = next(entry for entry in entries if entry["source_type"] == "image")
    image["attributes"].update(damage_visible=False, zone_fully_visible=True, zone="rear")
    assert audit(entries) == []
    image["attributes"]["zone"] = "front_left_door"
    image["confidence"] = 0.4
    assert audit(entries) == []
    image["confidence"] = 1.0
    assert audit(entries)[0].evidence_ids == (image["evidence_id"], "ev-pdf-estimate-zones")
