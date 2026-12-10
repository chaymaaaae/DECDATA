# Architecture de VeriClaim — niveau intermédiaire

```text
CLI → validation et normalisation du dossier automobile
  → extraction : formulaire, devis (TXT/PDF/OCR), photos (YOLO)
  → contrôle de cohérence et identification des contradictions
  → recherche des clauses dans le contrat applicable et checks de couverture
  → score de risque et validation de l'EvidenceStore
  → arbitrage à partir du registre seul → validation des citations
  → décision JSON : couvert, non couvert, ou revue humaine / fraude
```

## Organisation du code

```text
src/vericlaim/
├── cli.py                  # Point d'entrée en ligne de commande
├── pipeline.py             # Exécute les étapes dans un ordre déterministe
├── intake.py               # Normalise les dossiers et leurs pièces jointes
├── evidence.py             # Assemble et valide l'EvidenceStore
├── extractors/             # Formulaire, devis, OCR et images
├── contracts/
│   ├── policy.py           # Recherche de police et règles de couverture
│   └── retrieval/          # Contrats versionnés, recherche BM25 et accès par ID
├── risk/
│   ├── consistency.py      # Compare les observations et relève les contradictions
│   └── fraud.py            # Calcule et explique le score de tri
└── arbitration/
    ├── decision.py         # Applique les règles à partir du registre validé
    └── citations.py        # Vérifie les preuves citées avant publication
```

Les jeux synthétiques et les clauses sont dans [`data/`](data/), le schéma du
registre dans [`contracts/`](contracts/), les tests dans [`tests/`](tests/), et les
scripts et rapports de mesure dans [`evaluation/`](evaluation/) et
[`results/`](results/). Les données et checkpoints locaux de vision restent
dans `data/vehide/` (source) et `data/raw/` (artefacts générés).

## Regle d'architecture

Le coordinateur est du code. Il determine les etapes, les retries et les etats d'erreur. Un modele de langage ne doit pas decider dynamiquement quelles etapes de controle sont necessaires.

## Frontiere EvidenceStore

Les specialistes lisent les pieces qui correspondent a leur role et ecrivent des preuves structurees. L'arbitre recoit uniquement le contenu valide de l'EvidenceStore. Le test minimal consiste a executer l'arbitre avec les pieces brutes indisponibles.

## Etats d'erreur minimaux

- `invalid_input` : dossier incomplet ou type de fichier non supporte ;
- `low_quality` : image, audio ou document inutilisable ;
- `extraction_failed` : extraction partielle ou en echec ;
- `citation_invalid` : preuve citee absente de l'EvidenceStore ;
- `needs_human_review` : ambiguite, risque eleve ou confiance insuffisante.

## Technologies possibles

Python, Pydantic, FastAPI, pytest, Next.js et TypeScript sont recommandes mais non obligatoires. LiteLLM, Transformers, Supabase et Langfuse sont des options. Une solution sans cloud est recevable si elle est reproductible.
