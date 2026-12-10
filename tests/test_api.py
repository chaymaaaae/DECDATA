import io
import json
import tempfile
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from vericlaim.api.main import app
from vericlaim.arbitration.decision import decide

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data/sample-claim"
client = TestClient(app)


def _zip(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        for name, data in files.items():
            bundle.writestr(name, data)
    return buffer.getvalue()


def _claim() -> dict:
    return {
        "claim_id": "CLM-UPLOAD-001",
        "policy_id": "POL-SYN-AUTO-001",
        "incident": {"date": "2026-11-17", "type": "collision",
                     "description": "Lateral impact while parking."},
        "estimated_amount_eur": 1850,
        "attachments": ["damage-left-side.svg", "repair-estimate.txt"],
    }


def _files(claim: dict | None = None) -> bytes:
    return _zip({
        "claim.json": json.dumps(claim or _claim()).encode(),
        "damage-left-side.svg": (SAMPLE / "damage-left-side.svg").read_bytes(),
        "repair-estimate.txt": (SAMPLE / "repair-estimate.txt").read_bytes(),
    })


def _upload(payload: bytes, claim_id: str | None = None):
    data = {"claim_id": claim_id} if claim_id else None
    return client.post("/api/claims", files={"archive": ("claim.zip", payload, "application/zip")}, data=data)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_claims_summarizes_all_four():
    response = client.get("/api/claims")
    assert response.status_code == 200
    claims = {item["claim_id"]: item for item in response.json()}
    assert set(claims) == {"CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"}
    assert claims["CLM-SYN-001"]["decision"] == "covered"
    assert claims["CLM-SYN-001"]["route"] == "automatic"
    assert claims["CLM-SYN-003"]["route"] == "fraud_review"


def test_claim_detail_combines_input_store_and_decision():
    response = client.get("/api/claims/CLM-SYN-001")
    assert response.status_code == 200
    body = response.json()
    assert body["claim"]["claim_id"] == "CLM-SYN-001"
    assert body["evidence_store"]["claim_id"] == "CLM-SYN-001"
    assert body["decision"]["decision"] == "covered"
    assert body["decision"]["eligible_amount_eur"] == 1550.0
    assert {item["path"] for item in body["claim"]["attachments"]} == {
        "../sample-claim/damage-left-side.svg", "../sample-claim/repair-estimate.txt"}


def test_evidence_and_decision_are_served_separately():
    store = client.get("/api/claims/CLM-SYN-003/evidence").json()
    decision = client.get("/api/claims/CLM-SYN-003/decision").json()
    assert store["claim_id"] == "CLM-SYN-003"
    assert decision["route"] == "fraud_review"
    assert decision["fraud_score"] == 0.75
    assert store["fraud"]["score"] == 0.75


def test_decision_endpoint_uses_only_the_evidence_store():
    body = client.get("/api/claims/CLM-SYN-001").json()
    assert decide(body["evidence_store"]) == body["decision"]


def test_unknown_claim_is_not_found():
    assert client.get("/api/claims/CLM-MISSING").status_code == 404
    assert client.get("/api/claims/CLM-MISSING/decision").status_code == 404


def test_reference_exposes_labels_and_metrics():
    body = client.get("/api/reference").json()
    assert len(body["expected"]) == 4
    assert body["metrics"]["development"]["coverage_correct"] == 4


def test_upload_runs_the_real_pipeline():
    response = _upload(_files())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["evidence_store"]["claim_id"] == "CLM-UPLOAD-001"
    assert body["decision"]["decision"] == "covered"
    assert body["decision"]["eligible_amount_eur"] == 1550.0
    assert any(entry["source_type"] == "image" for entry in body["evidence_store"]["evidences"])


def test_upload_accepts_list_claims_with_claim_id():
    payload = _zip({
        "claim.json": json.dumps([_claim()]).encode(),
        "damage-left-side.svg": (SAMPLE / "damage-left-side.svg").read_bytes(),
        "repair-estimate.txt": (SAMPLE / "repair-estimate.txt").read_bytes(),
    })
    assert _upload(payload).status_code == 400
    assert _upload(payload, "CLM-UPLOAD-001").status_code == 200


def test_upload_supports_document_images(monkeypatch):
    from PIL import Image

    from vericlaim.extractors import ocr

    monkeypatch.setattr(ocr, "photo_lines", lambda path: [
        ("Reference: DEV-001", 1.0),
        ("Zone: aile avant gauche et portiere avant gauche", 1.0),
        ("Montant total TTC: 1850 EUR", 1.0),
        ("Date du devis: 2026-11-18", 1.0),
    ])
    buffer = io.BytesIO()
    Image.new("RGB", (40, 20), "white").save(buffer, format="PNG")
    claim = _claim() | {
        "attachments": ["damage-left-side.svg", {"type": "document", "path": "estimate.png"}],
    }
    payload = _zip({
        "claim.json": json.dumps(claim).encode(),
        "damage-left-side.svg": (SAMPLE / "damage-left-side.svg").read_bytes(),
        "estimate.png": buffer.getvalue(),
    })
    response = _upload(payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["decision"]["decision"] == "covered"
    assert body["decision"]["eligible_amount_eur"] == 1550.0
    assert any(entry["attributes"].get("extraction_method") == "paddleocr"
               for entry in body["evidence_store"]["evidences"])


def test_upload_rejects_path_traversal():
    assert _upload(_zip({"../evil.txt": b"x", "claim.json": b"{}"})).status_code == 400


def test_upload_rejects_unsupported_types():
    assert _upload(_zip({"claim.json": b"{}", "payload.exe": b"x"})).status_code == 400


def test_upload_requires_a_claim_json():
    response = _upload(_zip({"notes.txt": b"x"}))
    assert response.status_code == 400
    assert "claim.json" in response.json()["detail"]


def test_upload_rejects_attachment_escape():
    claim = _claim() | {"attachments": ["../outside.txt", "repair-estimate.txt"]}
    payload = _zip({
        "claim.json": json.dumps(claim).encode(),
        "repair-estimate.txt": (SAMPLE / "repair-estimate.txt").read_bytes(),
    })
    assert _upload(payload).status_code == 400


def test_upload_cleans_up_temp_files(monkeypatch):
    created = {}
    original = tempfile.TemporaryDirectory

    def tracking(prefix=None):
        handle = original(prefix=prefix)
        created["path"] = Path(handle.name)
        return handle

    monkeypatch.setattr(tempfile, "TemporaryDirectory", tracking)
    response = _upload(_files())
    assert response.status_code == 200, response.text
    assert created["path"].exists() is False
