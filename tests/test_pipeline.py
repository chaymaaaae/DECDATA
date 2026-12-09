import json
from pathlib import Path

from vericlaim.extractors.image import ImageExtractor
from vericlaim.pipeline import run_extraction

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/synthetic-dataset"
FIXTURES = ROOT / "data/sample-claim"


def run(source, claim_id=None):
    return run_extraction(source, claim_id, schema_path=ROOT / "contracts/evidence-store.schema.json",
                          images=ImageExtractor(FIXTURES))


def test_reference_claim_produces_all_three_sources():
    result = run(BATCH / "claims.json", "CLM-SYN-001")
    reference = json.loads((BATCH / "reference-evidence-store.json").read_text())
    expected = {entry["evidence_id"]: entry for entry in reference["evidences"] if entry["source_type"] != "contract"}
    actual = {entry["evidence_id"]: entry for entry in result["evidences"]}
    assert actual.keys() == expected.keys()
    for key, fixture in expected.items():
        assert actual[key]["source_ref"] == fixture["source_ref"]
        for name, value in fixture["attributes"].items():
            assert actual[key]["attributes"][name] == value
    assert result["consistency"]["issues"] == []


def test_standalone_claim_normalizes_nested_fields():
    result = run(FIXTURES / "claim.json")
    by_id = {entry["evidence_id"]: entry for entry in result["evidences"]}
    assert by_id["ev-form-policy-id"]["attributes"]["policy_id"] == "POL-SYN-001"
    assert by_id["ev-form-declared-amount"]["source_ref"] == "claim.json#/incident/estimated_amount_eur"
    assert sum(entry["source_type"] == "image" for entry in result["evidences"]) == 3


def test_missing_estimate_preserves_form_and_image():
    result = run(BATCH / "claims.json", "CLM-SYN-002")
    assert {entry["source_type"] for entry in result["evidences"]} == {"form", "image"}
    assert result["consistency"]["status"] == "ambiguous"
    assert result["consistency"]["issues"] == ["invalid_input: repair estimate: no attachment supplied"]
