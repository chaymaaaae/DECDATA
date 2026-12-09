---
name: vericlaim-pipeline
description: Use for VeriClaim intake, modality extraction, EvidenceStore schema, contract RAG, fraud scoring, consistency, arbitration, citations, and error handling.
---

# Pipeline and data contracts

## Reference design

`Validate → classify → deterministic orchestrator → modality extractors → EvidenceStore → contract reasoner + fraud aggregator → consistency audit → blind arbiter → decision/review → optional draft letter`

- The coordinator is code: it owns steps, retries, and error states. A model must not decide which checks run. Specialists see the raw inputs relevant to their role and emit structured evidence. The arbiter receives only the validated EvidenceStore. Test it with the raw files unavailable.
- Retrieve clauses from the contract corpus, preserve source references, and make the retrieved support available inside the store before arbitration. Score fraud risk with explainable signals and an explicit review threshold; the repo supplies no fixed weights or threshold. Missing evidence alone calls for review, not a fraud finding. Material contradictions can warrant fraud review; a score is not proof.

## EvidenceStore contract

`contracts/evidence-store.schema.json` is the authoritative Draft 2020-12 schema:

| Object | Required fields | Constraints and optional fields |
| --- | --- | --- |
| Root | `claim_id`, `domain`, `evidences`, `fraud`, `consistency` | `claim_id`: string; `domain`: `auto`; `evidences`: array |
| Evidence item | `evidence_id`, `source_type`, `claim`, `confidence` | `evidence_id`: `^ev-[a-z0-9-]+$`; `source_type`: `form`, `image`, `pdf`, `audio`, or `contract`; `claim`: string; `confidence`: number in `[0,1]`; optional `source_ref` string and `attributes` object |
| `fraud` | `score`, `signals` | `score`: number in `[0,1]`; `signals`: string array |
| `consistency` | `status`, `issues` | `status`: `consistent`, `ambiguous`, or `inconsistent`; `issues`: string array |

Validate structured outputs and check citations separately: the EvidenceStore schema does not enforce referential integrity for decision citations. Each decision assertion must cite an existing `evidence_id`, and that evidence must actually support it. The result example and test labels also show clause IDs like `C-01`; those are contract identifiers, not valid `evidence_id` values. Keep clause IDs linked to `ev-*` contract evidence (for example through `source_ref` or `attributes`) and verify the clause against the policy text. Reject invalid output explicitly and make the failure observable.

## Decisions and errors

- Keep coverage separate from routing and risk. The expected cases use coverage `covered`, `not_covered`, and `undetermined`, and routes `automatic`, `human_review`, and `fraud_review`.
- `RESULTS_EXPECTATIONS.md` requires a claim identifier, decision, route, fraud risk, citations, and confidence. Its example uses `claim_id`, `decision`, `route`, `fraud_score`, `fraud_signals`, `eligible_amount_eur`, `citations`, `confidence`, `needs_human_review`, and `explanation`. Document any alternative naming or result schema; this example is distinct from the EvidenceStore schema.
- Reference states in `ARCHITECTURE.md`: `invalid_input` (incomplete/unsupported input), `low_quality` (unusable media or document), `extraction_failed` (partial/failed extraction), `citation_invalid` (unresolvable evidence citation), and `needs_human_review` (ambiguity, elevated risk or low confidence). Preserve a usable state for degraded claims and surface the reason for review.
