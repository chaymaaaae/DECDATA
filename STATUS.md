# VeriClaim implementation status

## Current submission experience

The primary flow is now a privacy-first individual-document submission:

1. The user enters the required claim fields.
2. The user uploads policy, estimate, accident-report, damage-photo, or supporting files one at a time.
3. Files are stored in an isolated temporary workspace and processed locally.
4. Existing deterministic extraction and OCR produce evidence candidates and issues.
5. The user reviews and edits the structured draft.
6. Confirmation generates an internal claim representation and invokes the existing EvidenceStore, contract, fraud, arbitration, and citation pipeline.

The legacy ZIP endpoint remains available at `/upload` and `POST /api/claims` for compatibility. New users should use `/submit` and the draft endpoints.

## Privacy boundary

The implementation does not use an external LLM, external AI API, or external OCR API. Uploaded content is processed locally. Draft files are written to an isolated temporary directory and removed after confirmation. The current draft index is in-memory; a process restart discards incomplete drafts.

## Implemented versus future work

- Implemented: manual claim form, categorized individual uploads, local OCR/document extraction, evidence preview, editable draft fields, confirmation, internal claim generation, existing decision pipeline reuse, legacy ZIP compatibility, AXA-inspired blue/white/red UI styling.
- Implemented: explicit rejection for unsupported file extensions and oversized draft documents.
- Future: durable draft persistence, background job progress, stronger document-specific policy/accident-report parsers, authentication and reviewer assignment, configurable draft expiration sweeps.
