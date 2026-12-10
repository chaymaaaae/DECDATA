"""FastAPI application exposing the VeriClaim pipeline.

Run from the repository root with ``vericlaim-api`` (or ``python -m vericlaim.api``)
after installing the ``web`` extra. When ``web/out`` exists it is served as the
single-page frontend on the same origin as ``/api``.
"""

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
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


@app.get("/api/reference")
def get_reference() -> dict:
    return service.reference()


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
