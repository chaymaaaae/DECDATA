# VeriClaim Requirements Checklist

This checklist records the requirements used for the upload workflow and frontend
review. It is derived from the repository documentation, not from UI assumptions.

## Core workflow

- [x] Receive and validate an automobile claim dossier. Source: `README.md`,
  **Travail demande aux equipes**.
- [x] Analyze at least two modalities. Source: `BRIEF.md`, **Mission** and
  **Intermediaire recommande**; `README.md`, **Travail demande aux equipes**.
- [x] Produce structured conclusions in an EvidenceStore. Source: `BRIEF.md`,
  **Mission**; `README.md`, **Principes non negociables**.
- [x] Retrieve applicable contract clauses and cite the supporting evidence.
  Source: `README.md`, **Recherche dans les contrats**; `ARCHITECTURE.md`,
  **Frontiere EvidenceStore**.
- [x] Calculate an explainable fraud-risk score and route ambiguous/risky cases
  to a human. Source: `BRIEF.md`, **Mission**; `README.md`, **Travail demande aux equipes**.
- [x] Handle a missing file, contradiction, or invalid output and keep the issue
  observable. Source: `README.md`, **Travail demande aux equipes** and
  **Principes non negociables**.

## Required decision output

- [x] Expose `claim_id`, `decision`, `route`, `fraud_score`, `fraud_signals`,
  `eligible_amount_eur`, `citations`, `confidence`, `needs_human_review`, and
  `explanation`. Source: `RESULTS_EXPECTATIONS.md`, **Fichier de sortie minimum**.
- [x] Make citations point to existing EvidenceStore evidence IDs. Source:
  `README.md`, **Principes non negociables**; `EVALUATOR_GUIDE.md`,
  **Verification de la tracabilite**.
- [x] Keep the arbiter limited to the validated EvidenceStore, not raw uploads.
  Source: `ARCHITECTURE.md`, **Frontiere EvidenceStore**; `README.md`,
  **Principes non negociables**.
- [x] Show clause checks as `met`, `not_met`, or `unknown` when provided by the
  backend. Source: `README.md`, **Recherche dans les contrats**.

## Required states and distinctions

- [x] `invalid_input`: incomplete dossier or unsupported file type.
- [x] `low_quality`: unusable image, audio, or document.
- [x] `extraction_failed`: partial or failed extraction.
- [x] `citation_invalid`: a cited proof is absent from the EvidenceStore.
- [x] `needs_human_review`: ambiguity, high risk, or insufficient confidence.
  Source: `ARCHITECTURE.md`, **Etats d'erreur minimaux**.
- [x] Distinguish a consistency mismatch from a technical upload failure: retain
  both values and sources, warn clearly, and route important conflicts to review.
  Source: `ARCHITECTURE.md`, **Etats d'erreur minimaux**; synthetic contract
  `C-04` in `data/synthetic-dataset/contracts/auto-policy-synthetic.md`.
- [x] Treat missing repair evidence as human review, not as proof of fraud.
  Source: synthetic contract `C-03` and `README.md`, **Extraction et controle du contrat**.
- [x] Treat a no-detection image result as inconclusive, not as proof of no damage.
  Source: `README.md`, **Recherche dans les contrats**; `results/README.md`,
  **VehiDE photo detector**.

## Frontend presentation requirements

- [x] Primary `/submit` flow: form, individual categorized uploads, local
  extraction, editable review, then confirmation. Source: `README.md`,
  **Soumission interactive privacy-first**; `STATUS.md`, **Current submission experience**.
- [x] Keep `/upload` and `POST /api/claims` as clearly labelled legacy ZIP
  compatibility. Source: `README.md`, **Soumission interactive privacy-first**.
- [x] Show uploaded documents, processing state, extracted fields, source
  references, confidence when supplied, issues, next steps, EvidenceStore facts,
  clauses, citations, fraud signals, decision, and review routing. Source:
  `BRIEF.md`, **Ce qui sera demontre**; `SUBMISSION.md`, **Format de demonstration**;
  `RESULTS_EXPECTATIONS.md`, **Fichier de sortie minimum**.
- [x] Show a readable normal case and an ambiguous/suspicious case. Source:
  `BRIEF.md`, **Ce qui sera demontre**; `EVALUATOR_GUIDE.md`, **Sequence de test commune**.
- [x] Keep the interface consistent with the official terminology and avoid
  invented metrics or unsupported AI results. Source: `RESULTS_EXPECTATIONS.md`,
  **Metriques a demander**; `EVALUATOR_GUIDE.md`, **Signaux d'alerte**.

## Demonstration and evaluation

- [x] `CLM-SYN-001`: covered, automatic, low risk, deductible applied.
- [x] `CLM-SYN-002`: human review because important evidence is missing.
- [x] `CLM-SYN-003`: fraud review for contradictions without an automatic fraud
  accusation.
- [x] `CLM-SYN-004`: not covered with the exclusion clause cited.
  Source: `RESULTS_EXPECTATIONS.md`, **Tests minimaux**; `EVALUATOR_GUIDE.md`,
  **Sequence de test commune**.
- [x] Preserve source references and stable field conventions for dates, euros,
  zones, and evidence IDs. Source: `data/synthetic-dataset/README.md`,
  **Phase 1 evidence map**.
- [x] Keep synthetic data and secrets out of the repository. Source:
  `DATASETS.md`, **Interdictions**; `COLLABORATION.md`, **Ce que l'organisateur doit verifier**.
- [x] Report tests, metrics, limits, latency, and estimated cost. Source:
  `SUBMISSION.md`, **A remettre**; `results/README.md`, **Claims** and
  **VehiDE photo detector**.

## Known documented limitations

- [ ] Durable draft persistence, authentication, reviewer assignment, and
  configurable expiration sweeps. Source: `STATUS.md`, **Implemented versus future work**.
- [ ] Arbitrary document layouts and complex tables. Source: `README.md`,
  **Devis scannes et photos de documents (PaddleOCR)**.
- [ ] Real-photo detection without the local YOLO checkpoint. Source:
  `README.md`, **Pour preparer VehiDE et entrainer un detecteur local**;
  `data/vehide/README.md`, **Regle de demonstration**.
- [ ] A generated project letter is optional in `BRIEF.md`, **Mission** and is
  not required for the current decision workflow.
