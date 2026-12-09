---
name: vericlaim-intermediate
description: Use for VeriClaim Intermediate scope, requirements, implementation planning, technology choices, and team workflow.
---

# Intermediate scope and strategy

**Team decision: Intermediate from day one.** Plan work around a complete two-modality automobile-claim flow. Never propose starting at Basic and upgrading later. The two-modality minimum in `README.md` matches the chosen scope in `BRIEF.md` and the Word brief.

## Objective and requirements

- Take a synthetic auto claim and produce a traceable coverage determination, explainable fraud-risk score, and automatic or human routing. The project also describes a draft claimant letter; `BRIEF.md` qualifies it as “if possible,” and the minimum decision artifact does not require it.
- Validate intake and analyze **two modalities**. Form JSON plus the provided text repair estimate (a stand-in for PDF) is a documented starting pair for the Intermediate flow. Cross-check extracted facts and merge them in the EvidenceStore.
- Retrieve relevant contract clauses with verified citations (contract RAG). Explain the fraud score with observable signals. Handle at least one degraded case and support human review for missing evidence, ambiguity, low confidence, or elevated risk as applicable.
- Build the EvidenceStore-only arbiter into Intermediate. Although the brief highlights it under Advanced, the README makes that boundary non-negotiable. See `vericlaim-pipeline` for the interface and failure rules and `vericlaim-evaluation` for acceptance and evidence of completion.
- The full multimodal chain, parallel orchestration, review portal, and evaluation dashboard belong to Advanced scope. Other insurance domains are in the broader Word brief; the checked-in schema restricts this prototype to `auto`.

## Repository baseline and implementation strategy

At skill creation the repository had project docs, a JSON Schema, synthetic fixtures, VehiDE download instructions, and `.env.example`. There was no application source, dependency manifest, executable pipeline, UI, or automated test suite. The architecture and outputs in the docs are specifications and examples. Check the current tree before assuming implementation status in a future session.

- Plan one vertical slice that includes both extractors, schema validation, clause retrieval, scoring, arbitration and routing, followed by coverage of all four supplied cases. A local, reproducible runner is acceptable; favor a complete measured chain over breadth.
- Keep technology choices provisional until adopted. Recommended options: Python, Pydantic, FastAPI, pytest, Next.js, and TypeScript. The Word brief suggests hybrid lexical/dense retrieval plus reranking for the full design; that stack is not mandated for Intermediate. LiteLLM/Transformers, an LLM provider, Supabase persistence, and Langfuse tracing are optional. `.env.example` lists integration settings; a local solution is valid, and secrets stay in an uncommitted `.env`.
- `COLLABORATION.md`: branch from `main` using the assigned `team-NN` name, publish the team branch, and do not push to `main`. Direct push to the central repository requires GitHub Write access; the docs recommend one representative per team.
