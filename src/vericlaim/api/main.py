"""FastAPI application exposing the VeriClaim pipeline.

Run from the repository root with ``vericlaim-api`` (or ``python -m vericlaim.api``)
after installing the ``web`` extra. When ``web/out`` exists it is served as the
single-page frontend on the same origin as ``/api``.
"""

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .service import ROOT, ClaimService, Settings

VERSION = "0.1.0"

app = FastAPI(title="VeriClaim API", version=VERSION)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

service = ClaimService(Settings.from_root())


def _handle(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=f"claim {exc.args[0]!r} not found")
    return HTTPException(status_code=400, detail=str(exc))


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": VERSION}


@app.get("/api/claims")
def list_claims() -> list[dict]:
    return service.claims()


@app.get("/api/claims/{claim_id}")
def get_claim(claim_id: str) -> dict:
    try:
        return service.claim(claim_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.get("/api/claims/{claim_id}/evidence")
def get_evidence(claim_id: str) -> dict:
    try:
        return service.evidence(claim_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.get("/api/claims/{claim_id}/decision")
def get_decision(claim_id: str) -> dict:
    try:
        return service.decision(claim_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.post("/api/claims/{claim_id}/explain")
def explain_claim(claim_id: str) -> dict:
    try:
        return service.explain_claim(claim_id)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.get("/api/reference")
def get_reference() -> dict:
    return service.reference()


@app.get("/api/review-cases")
def list_review_cases() -> list[dict]:
    return service.review_cases()


@app.get("/api/review-cases/{case_id}")
def get_review_case(case_id: str) -> dict:
    try:
        return service.review_case(case_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.post("/api/review-cases/{case_id}/explain")
def explain_review_case(case_id: str) -> dict:
    try:
        return service.explain_review_case(case_id)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.get("/api/review-cases/{case_id}/documents/{document_id}")
def get_review_document(case_id: str, document_id: str):
    try:
        path = service.review_document(case_id, document_id)
        return FileResponse(path)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.post("/api/drafts")
async def create_draft(payload: dict) -> dict:
    try:
        return service.create_draft(payload)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.get("/api/drafts/{draft_id}")
def get_draft(draft_id: str) -> dict:
    try:
        return service.draft(draft_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.patch("/api/drafts/{draft_id}")
async def update_draft(draft_id: str, payload: dict) -> dict:
    try:
        return service.update_draft(draft_id, payload)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.post("/api/drafts/{draft_id}/validate")
def validate_draft(draft_id: str) -> dict:
    try:
        return service.validate_draft(draft_id)
    except (KeyError, ValueError) as exc:
        raise _handle(exc) from exc


@app.post("/api/drafts/{draft_id}/documents")
async def upload_draft_document(
    draft_id: str,
    document: UploadFile = File(...),
    category: str = Form(...),
) -> dict:
    payload = await document.read(service.settings.max_file_bytes + 1)
    try:
        return service.add_draft_document(draft_id, document.filename or "document", category, payload)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.delete("/api/drafts/{draft_id}/documents/{document_id}")
def remove_draft_document(draft_id: str, document_id: str) -> dict:
    try:
        return service.remove_draft_document(draft_id, document_id)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.post("/api/drafts/{draft_id}/confirm")
def confirm_draft(draft_id: str) -> dict:
    try:
        return service.confirm_draft(draft_id)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


@app.post("/api/claims")
async def upload_claim(archive: UploadFile = File(...), claim_id: str | None = Form(None)) -> dict:
    payload = await archive.read(service.settings.max_archive_bytes + 1)
    try:
        return service.run_upload(payload, claim_id or None)
    except (KeyError, ValueError, OSError) as exc:
        raise _handle(exc) from exc


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    uvicorn.run("vericlaim.api.main:app", host=host, port=port)


frontend = Path(ROOT) / "web/out"
if frontend.is_dir():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")


if __name__ == "__main__":
    run()
