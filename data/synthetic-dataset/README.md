# Synthetic claims dataset

This public pack gives teams complete, synthetic insurance cases. It is designed to complement VehiDE: VehiDE supplies vehicle-damage images, while this pack supplies the insurance context around a claim.

## Contents

- `claims.json`: claim forms and attachment references;
- `policies.json`: policy, coverage, deductible and effective dates;
- `contracts/auto-policy-synthetic.md`: contract clauses for the RAG agent;
- `expected-results.json`: development labels and expected routing outcomes.
- `reference-evidence-store.json`: Phase 1 handoff for `CLM-SYN-001`, a manually assembled example for form, document, image, and contract evidence. It is a development fixture, not a runtime input or a generated decision.

## Phase 1 evidence map: `CLM-SYN-001`

This example follows [`contracts/evidence-store.schema.json`](../../contracts/evidence-store.schema.json). The two teammates can build against the same field and source conventions:

| Facts | Source | Evidence IDs |
| --- | --- | --- |
| Policy reference, incident date, collision while parking, declared €1,850 | `claims.json` | `ev-form-policy-id`, `ev-form-incident-date`, `ev-form-incident-type`, `ev-form-incident-description`, `ev-form-declared-amount` |
| Estimate `DEV-001`, dated 2026-11-18, quoted front-left fender and door, total €1,850 including tax | `../sample-claim/repair-estimate.txt` | `ev-pdf-estimate-reference`, `ev-pdf-estimate-date`, `ev-pdf-estimate-zones`, `ev-pdf-estimate-amount` |
| Illustrated damage to the front-left door | `../sample-claim/damage-left-side.svg` | `ev-image-left-side-damage` |
| Policy coverage, effective dates, €300 deductible | `policies.json` | `ev-policy-coverage`, `ev-policy-effective-dates`, `ev-policy-deductible` |
| Collision conditions and deductible rule | `contracts/auto-policy-synthetic.md` | `ev-contract-c-01`, `ev-contract-c-05` |

- `source_ref` paths are relative to this directory. JSON fragments are JSON Pointers; text/SVG fragments use `#L<n>` for one-based line numbers. Contract fragments are original clause IDs. A citation uses the corresponding `ev-*` ID.
- Dates use `YYYY-MM-DD`; EUR fields use numeric euros. Keep `declared_amount_eur` and the document's `amount_eur` separate so they can be compared. Use stable zone keys such as `front_left_door` for comparison. Image boxes use `[x_min, y_min, x_max, y_max]` in source coordinates; the SVG box covers the annotated region, not a model prediction.
- The estimate uses `source_type: pdf` because it stands in for a PDF. Policy records and clauses use `contract`; distinguish them by their source reference and attributes.
- `confidence: 1.0` in this fixture means the value was transcribed directly from a known synthetic source, including the scripted SVG annotation. It is not a claim-veracity or model-confidence score. Image severity remains `unknown`. The photo's illustrated door damage corroborates only that zone; it does not establish damage to the fender or repair cost.
- `fraud.score: 0.0` with no signals and `consistency.status: consistent` describe this reference case only; they are not computed by a Phase 1 pipeline. Preserve separate observations and their evidence IDs when future cases conflict.

## Cases

| Case | Scenario | Expected route |
| --- | --- | --- |
| `CLM-SYN-001` | Covered collision, complete evidence | Automatic decision |
| `CLM-SYN-002` | Covered collision, missing repair evidence | Human review |
| `CLM-SYN-003` | Timing and amount inconsistencies | Fraud review |
| `CLM-SYN-004` | Excluded type of damage | Decline with contract citation |

The labels are intentionally visible for development. Teams should keep a separate hidden evaluation split for their final metrics and should not tune only on these four cases.

All names, identifiers, amounts and events are fictional. Do not replace them with real customer data.
