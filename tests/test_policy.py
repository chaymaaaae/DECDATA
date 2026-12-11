import json
from pathlib import Path

import pytest

from vericlaim.extractors.image import ImageExtractor
from vericlaim.pipeline import run_decision, run_extraction

ROOT = Path(__file__).resolve().parents[1]
BATCH = ROOT / "data/synthetic-dataset"
FIXTURES = ROOT / "data/sample-claim"
POLICIES = BATCH / "policies.json"
CONTRACT = BATCH / "contracts/auto-policy-synthetic.md"


def run(claim_id, *, source=BATCH / "claims.json", policies=POLICIES, contract=CONTRACT):
    store = run_extraction(source, claim_id, schema_path=ROOT / "contracts/evidence-store.schema.json",
                           images=ImageExtractor(FIXTURES), policies_path=policies, contract_path=contract)
    return store, {entry["evidence_id"]: entry for entry in store["evidences"]}


def test_collision_retrieves_cited_conditions_and_deductible():
    store, entries = run("CLM-SYN-001")
    assert not store["consistency"]["issues"]
    assert entries["ev-policy-deductible"]["source_ref"] == "policies.json#/0/deductible_eur"
    assert entries["ev-policy-deductible"]["attributes"]["deductible_eur"] == 300
    for clause in ("C-01", "C-05"):
        entry = entries[f"ev-contract-{clause.lower()}"]
        assert entry["source_ref"] == f"contracts/auto-policy-synthetic.md#{clause}"
        assert entry["claim"] in CONTRACT.read_text()
        for check in entry["attributes"]["checks"].values():
            assert check["status"] == "met"
            assert check["evidence_ids"] and set(check["evidence_ids"]) <= entries.keys()


@pytest.mark.parametrize("start, status", [("2026-11-17", "met"), ("2026-11-18", "not_met")])
def test_checks_policy_date_boundaries(tmp_path, start, status):
    rows = json.loads(POLICIES.read_text())
    rows[0]["effective_from"] = start
    path = tmp_path / "policies.json"
    path.write_text(json.dumps(rows))
    _, entries = run("CLM-SYN-001", policies=path)
    assert entries["ev-contract-c-01"]["attributes"]["checks"]["policy_active_on_incident_date"]["status"] == status


def test_unknown_policy_is_flagged_without_assuming_terms():
    store, entries = run("CLM-DEMO-001", source=FIXTURES / "claim.json")
    assert "ev-form-policy-id" in entries
    assert not any(key.startswith("ev-policy-") for key in entries)
    assert any("policy 'POL-SYN-001' not found" in issue for issue in store["consistency"]["issues"])


def test_mechanical_failure_retrieves_exclusion():
    _, entries = run("CLM-SYN-004")
    check = entries["ev-contract-c-02"]["attributes"]["checks"]["mechanical_failure_without_collision"]
    assert check == {"status": "met", "evidence_ids": ["ev-form-incident-type", "ev-form-incident-description"]}
    assert "ev-contract-c-05" not in entries


def test_missing_estimate_retrieves_evidence_requirement():
    _, entries = run("CLM-SYN-002")
    check = entries["ev-contract-c-03"]["attributes"]["checks"]["incident_description_and_repair_evidence"]
    assert check["status"] == "unknown"
    assert "ev-contract-c-05" not in entries


def test_missing_clause_is_reported_without_fabricating_evidence(tmp_path):
    path = tmp_path / CONTRACT.name
    path.write_text(CONTRACT.read_text().split("## Clause C-05")[0])
    store, entries = run("CLM-SYN-001", contract=path)
    assert "ev-contract-c-05" not in entries
    assert "ev-policy-deductible" in entries
    assert any("clause C-05 missing or empty" in issue for issue in store["consistency"]["issues"])
    assert run_decision(store)["route"] == "human_review"


def test_alternate_version_is_cited_instead_of_applying_old_deductible(tmp_path):
    rows = json.loads(POLICIES.read_text())
    rows[0]["contract"] = {"version": "synthetic-v2", "file": "auto-policy-synthetic-v2.md"}
    path = tmp_path / "policies.json"
    path.write_text(json.dumps(rows))
    store, entries = run("CLM-SYN-001", policies=path)
    clause = entries["ev-contract-c-05"]
    assert clause["attributes"]["contract_version"] == "synthetic-v2"
    assert clause["source_ref"].endswith("auto-policy-synthetic-v2.md#C-05")
    assert "additional parking deductible" in clause["claim"]
    assert "checks" not in clause["attributes"]
    assert "ev-contract-c-06" in entries
    result = run_decision(store)
    assert result["route"] == "human_review" and result["eligible_amount_eur"] is None
    assert {"C-05", "C-06"} <= set(result["clause_ids"])


def test_missing_bound_version_does_not_fall_back(tmp_path):
    rows = json.loads(POLICIES.read_text())
    rows[0]["contract"] = {"version": "missing", "file": "missing.md"}
    path = tmp_path / "policies.json"
    path.write_text(json.dumps(rows))
    store, entries = run("CLM-SYN-001", policies=path)
    assert "ev-policy-deductible" in entries and "ev-contract-c-01" not in entries
    assert run_decision(store)["route"] == "human_review"


def test_uploaded_policy_terms_are_used_as_authoritative_evidence(tmp_path):
    policy = tmp_path / "uploaded-policy.txt"
    policy.write_text(
        "Policy ID: POL-SYN-AUTO-001\n"
        "Effective from: 2026-01-01\n"
        "Effective to: 2026-12-31\n"
        "Coverage: Collision damage\n"
        "Deductible: 999 EUR\n"
    )
    claim = json.loads((BATCH / "claims.json").read_text())[0]
    claim["attachments"] = [
        {"type": "image", "category": "damage_photo", "path": str(FIXTURES / "damage-left-side.svg")},
        {"type": "document", "category": "repair_estimate", "path": str(FIXTURES / "repair-estimate.txt")},
        {"type": "document", "category": "policy", "path": policy.name},
    ]
    source = tmp_path / "claim.json"
    source.write_text(json.dumps(claim))

    store, entries = run("CLM-SYN-001", source=source)

    assert not store["consistency"]["issues"]
    assert entries["ev-policy-deductible"]["attributes"]["deductible_eur"] == 999.0
    assert entries["ev-policy-deductible"]["source_ref"].startswith("uploaded-policy.txt#")


def test_unreadable_uploaded_policy_does_not_fall_back_to_repository_terms(tmp_path):
    policy = tmp_path / "uploaded-policy.txt"
    policy.write_text("not a recognizable policy document")
    claim = json.loads((BATCH / "claims.json").read_text())[0]
    claim["attachments"] = [
        {"type": "image", "category": "damage_photo", "path": str(FIXTURES / "damage-left-side.svg")},
        {"type": "document", "category": "repair_estimate", "path": str(FIXTURES / "repair-estimate.txt")},
        {"type": "document", "category": "policy", "path": policy.name},
    ]
    source = tmp_path / "claim.json"
    source.write_text(json.dumps(claim))

    store, entries = run("CLM-SYN-001", source=source)

    assert not any(key.startswith("ev-policy-") for key in entries)
    assert any("policy record has missing or invalid fields" in issue for issue in store["consistency"]["issues"])
