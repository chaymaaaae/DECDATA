---
name: vericlaim-evaluation
description: Use for VeriClaim sample claims, VehiDE and synthetic datasets, acceptance tests, metrics, grading, demo, and hackathon submission.
---

# Data, acceptance, and submission

## Inputs and fixtures

- `data/sample-claim/`: `claim.json` is `CLM-DEMO-001`, a single auto form with typed attachment references. `repair-estimate.txt` is a synthetic document labeled `pdf` in the form: €1,850 TTC, dated `2026-11-18`. The three SVGs illustrate left-side damage and undamaged front/rear views. `expected-evidence-store.json` is reference output, not pipeline input or evidence to copy.
- `data/synthetic-dataset/`: `claims.json` is an array with top-level `policy_id` and `estimated_amount_eur`, `incident.type`, and string attachment paths relative to that dataset directory. This input shape differs from the single sample form. Join policy data from `policies.json`; look up coverage, effective dates, and `deductible_eur`. `contracts/auto-policy-synthetic.md` is the clause corpus. `expected-results.json` contains visible development labels; keep it out of runtime logic.
- **VehiDE** is the principal recommended vehicle-damage image dataset (Kaggle, about 2.35 GB, 13,945 photos, 32,000+ annotated instances; Apache 2.0 is indicated). `data/vehide/README.md` has download instructions; images are not shipped or to be committed. `DATASETS.md` also describes CarDD (license form required), document/audio corpora, and tabular fraud sources. External data is optional for a form + document flow; verify licensing, attribution, and redistribution if used. Use synthetic demonstration data only; no real customer information.

## Required acceptance cases

| Case | Expected result | Required clauses |
| --- | --- | --- |
| `CLM-SYN-001` | `covered` / `automatic`, low risk, €1,850 − €300 = €1,550 eligible | `C-01` collision, `C-05` deductible |
| `CLM-SYN-002` | `undetermined` / `human_review`, unknown risk; repair estimate missing | `C-03` evidence requirement |
| `CLM-SYN-003` | `undetermined` / `fraud_review`, high risk; repair estimate predates incident and €1,850 conflicts with €9,800 declared | `C-01`, `C-04` material contradictions |
| `CLM-SYN-004` | `not_covered` / `automatic`, low risk; mechanical failure without collision | `C-02` exclusion |

Run all four plus at least one perturbation (missing file, changed date, or unreadable input). Verify traceability by checking that citations exist and support the result, invalid outputs are rejected, and arbitration works without raw attachments. Use a separate held-out synthetic split for final metrics; the visible cases are development and demo fixtures.

## Measurements and handoff

- Report decision accuracy, routing precision, review/abstention rate, and invalid-citation rate (target zero). Measure extraction accuracy, evidence support, and schema errors or regenerations. Report fraud score distribution and threshold, plus precision/recall/F1, confusion matrix and error examples when labels support them. Record mean/p95 latency, per-agent failures, degraded-input behavior, and estimated cost per claim.
- `EVALUATION.md` rubric: completeness 25, multimodality 20, fraud/decision 15, evaluation 15, traceability 10, code/docs 10, demo 5. `EVALUATOR_GUIDE.md` supplies scoring anchors and the common test procedure.
- `SUBMISSION.md` and `RESULTS_EXPECTATIONS.md`: provide a reproducible repo with install/run instructions, EvidenceStore schema, `results/example-decision.json` or equivalent demo output, cited decision and explained fraud signals, review/error example, tests and measured results, limitations, cost, latency, and risks. In the 5–8 minute presentation show a normal and a degraded or suspicious claim, from inputs and specialist outputs through evidence, decision, and review behavior.
