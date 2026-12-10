"""Measure lexical clause recall on a small labeled synthetic query set."""

import argparse
import json
from pathlib import Path

from vericlaim.contracts.retrieval.corpus import load_clauses
from vericlaim.contracts.retrieval.models import ContractRef
from vericlaim.contracts.retrieval.search import ClauseIndex

CORPUS = Path(__file__).resolve().parents[1] / "data/synthetic-dataset/contracts"
CONTRACTS = {"synthetic-v1": "auto-policy-synthetic.md", "synthetic-v2": "auto-policy-synthetic-v2.md"}
QUERIES = [
    ("synthetic-v1", "parking impact collision covered policy effective dates", ("C-01",)),
    ("synthetic-v1", "engine failure no insured collision exclusion", ("C-02",)),
    ("synthetic-v1", "missing evidence and incident description needs review", ("C-03",)),
    ("synthetic-v1", "contradictions declared date repair estimate fraud review", ("C-04",)),
    ("synthetic-v1", "deductible subtracted eligible repair amount", ("C-05",)),
    ("synthetic-v2", "parking collision additional deductible endorsement", ("C-05", "C-06")),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--top-k", type=int, default=3)
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k must be positive")
    indexes = {version: ClauseIndex(load_clauses(ContractRef(version, CORPUS / file)))
               for version, file in CONTRACTS.items()}
    rows = []
    for version, query, required in QUERIES:
        returned = [hit.clause.clause_id for hit in indexes[version].search(query, limit=args.top_k)]
        rows.append({"version": version, "query": query, "required": required, "returned": returned,
                     "missing": sorted(set(required) - set(returned))})
    total = sum(len(row["required"]) for row in rows)
    found = total - sum(len(row["missing"]) for row in rows)
    print(json.dumps({"top_k": args.top_k, "required_clauses_found": found, "required_clauses_total": total,
                      "micro_recall": found / total, "queries": rows}, indent=2))


if __name__ == "__main__":
    main()
