import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from vericlaim import cli
from vericlaim.cli import main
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


@pytest.mark.parametrize("problem, code", [
    ("removed", "invalid_input"),
    ("unreadable", "low_quality"),
    ("partial", "extraction_failed"),
])
def test_degraded_estimate_returns_actionable_review(tmp_path, capsys, problem, code):
    estimate = tmp_path / "estimate.txt"
    if problem == "unreadable":
        estimate.write_bytes(b"\xff\xfe")
    elif problem == "partial":
        original = (FIXTURES / "repair-estimate.txt").read_text()
        estimate.write_text(original.split("Date du devis:")[0])
    args = degraded_claim(tmp_path, FIXTURES / "damage-left-side.svg", estimate)
    main(args)
    store = json.loads(capsys.readouterr().out)
    entries = {entry["evidence_id"] for entry in store["evidences"]}
    assert {"ev-form-incident-date", "ev-image-left-side-damage"} <= entries
    if problem == "partial":
        assert "ev-pdf-estimate-amount" in entries
        assert "ev-pdf-estimate-date" not in entries

    main([*args, "--decision"])
    result = json.loads(capsys.readouterr().out)
    assert (result["decision"], result["route"], result["fraud_score"]) == ("undetermined", "human_review", 0)
    assert result["eligible_amount_eur"] is None
    assert any(issue["source"] == "estimate.txt" and issue["code"] == code for issue in result["issues"])
    assert any("Provide a readable, complete repair estimate" in step for step in result["next_steps"])
    assert result["citations"] and set(result["citations"]) <= entries


def test_corrupt_photo_does_not_block_supported_coverage(tmp_path, capsys):
    photo = tmp_path / "photo.jpg"
    photo.write_bytes(b"not a JPEG")
    args = degraded_claim(tmp_path, photo, FIXTURES / "repair-estimate.txt")
    main([*args, "--decision"])
    result = json.loads(capsys.readouterr().out)
    assert (result["decision"], result["route"], result["eligible_amount_eur"]) == ("covered", "automatic", 1550)
    assert result["issues"] == [{"code": "low_quality", "source": "photo.jpg", "detail": "cannot decode photo", "kind": "image"}]
    assert result["next_steps"] == []


@pytest.mark.parametrize("has_estimate, outcome, route", [
    (True, "covered", "automatic"),
    (False, "undetermined", "human_review"),
])
def test_no_detection_is_inconclusive(tmp_path, capsys, monkeypatch, has_estimate, outcome, route):
    photo = tmp_path / "photo.jpg"
    Image.new("RGB", (32, 32)).save(photo)
    # Emulate an empty YOLO result without requiring the optional model or dataset in CI.
    monkeypatch.chdir(tmp_path)
    cli.DEFAULT_WEIGHTS.parent.mkdir(parents=True)
    cli.DEFAULT_WEIGHTS.touch()
    empty = SimpleNamespace(tolist=lambda: [])

    def predict(image, *, conf, imgsz, verbose):
        assert imgsz == 640
        return [SimpleNamespace(boxes=SimpleNamespace(xyxy=empty, conf=empty, cls=empty))]

    def load(weights, *, task):
        assert Path(weights) == cli.DEFAULT_WEIGHTS and task == "detect"
        return SimpleNamespace(predict=predict)

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=load))
    estimate = FIXTURES / "repair-estimate.txt" if has_estimate else tmp_path / "missing-estimate.txt"
    args = degraded_claim(tmp_path, photo, estimate)
    main(args)
    store = json.loads(capsys.readouterr().out)
    assert not any(entry["source_type"] == "image" for entry in store["evidences"])
    main([*args, "--decision"])
    result = json.loads(capsys.readouterr().out)
    assert (result["decision"], result["route"], result["fraud_score"]) == (outcome, route, 0)
    assert any(issue["kind"] == "image" and "damage status remains unknown" in issue["detail"]
               for issue in result["issues"])


def test_changed_estimate_date_triggers_cited_fraud_review(tmp_path, capsys):
    estimate = tmp_path / "estimate.txt"
    estimate.write_text((FIXTURES / "repair-estimate.txt").read_text().replace("2026-11-18", "2026-11-16"))
    args = degraded_claim(tmp_path, FIXTURES / "damage-left-side.svg", estimate)
    main([*args, "--decision"])
    result = json.loads(capsys.readouterr().out)
    assert (result["decision"], result["route"], result["fraud_score"]) == ("undetermined", "fraud_review", 0.4)
    assert {"ev-form-incident-date", "ev-pdf-estimate-date", "ev-contract-c-04"} <= set(result["citations"])
    assert result["next_steps"]


def degraded_claim(tmp_path, photo, estimate):
    claim = json.loads((BATCH / "claims.json").read_text())[0]
    claim["attachments"] = [path.name if path.parent == tmp_path else str(path) for path in (photo, estimate)]
    source = tmp_path / "claim.json"
    source.write_text(json.dumps(claim))
    return ["--source", str(source), "--schema", str(ROOT / "contracts/evidence-store.schema.json"),
            "--fixtures", str(FIXTURES), "--policies", str(BATCH / "policies.json"),
            "--contract", str(BATCH / "contracts/auto-policy-synthetic.md")]
