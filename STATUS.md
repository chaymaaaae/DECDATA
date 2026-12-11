# VeriClaim implementation status

## Current submission experience

The primary flow is now a privacy-first individual-document submission:

1. The system creates an empty draft with a generated claim ID.
2. The user uploads policy, estimate, accident-report, damage-photo, or supporting files one at a time.
3. Files are stored in an isolated temporary workspace and processed locally.
4. Existing deterministic extraction and OCR populate the draft and produce evidence candidates and issues.
5. The user reviews the extracted draft and any missing or conflicting information.
6. Confirmation generates an internal claim representation and invokes the existing EvidenceStore, contract, fraud, arbitration, and citation pipeline.

The legacy ZIP endpoint remains available at `/upload` and `POST /api/claims` for compatibility. New users should use `/submit` and the draft endpoints.

## Privacy boundary

The core extraction and decision pipeline does not require an external LLM, external AI API, or external OCR API. Uploaded content is processed locally. If `GEMINI_API_KEY` is configured, the optional human-review explanation sends only the structured EvidenceStore, decision, consistency, and fraud data to Gemini; raw PDFs and photos remain local. Draft files are written to isolated temporary directories. Confirmed human-review cases retain local document copies in an in-memory review queue; a process restart discards incomplete drafts and review cases.

## Implemented versus future work

- Implemented: generated-ID document-first flow, categorized individual uploads, local OCR/document extraction, evidence preview, editable extracted draft fields, confirmation, internal claim generation, existing decision pipeline reuse, legacy ZIP compatibility, AXA-inspired blue/white/red UI styling.
- Implemented: explicit rejection for unsupported file extensions and oversized draft documents.
- Implemented: human-review queue with retained local documents and optional Gemini explanation generated from structured evidence only.
- Future: durable draft persistence, background job progress, stronger document-specific policy/accident-report parsers, authentication and reviewer assignment, configurable draft expiration sweeps.
