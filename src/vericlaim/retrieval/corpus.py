"""Load one applicable contract and preserve its source text."""

import re
from pathlib import Path

from .models import Clause, ContractRef

HEADING = re.compile(r"^##[ \t]+Clause[ \t]+(C-\d+)[ \t]+-[ \t]+([^\n]+)$", re.M)
REFERENCE = re.compile(r"\bC-\d+\b")


def resolve_contract(binding: object, default_path: Path) -> ContractRef:
    if binding is None:
        return ContractRef("unversioned", default_path)
    if not isinstance(binding, dict):
        raise ValueError("invalid policy contract binding")
    version, filename = binding.get("version"), binding.get("file")
    if not isinstance(version, str) or not version.strip() or not isinstance(filename, str) or not filename.strip():
        raise ValueError("policy contract binding needs a version and file")
    root = default_path.parent.resolve()
    path = (root / filename).resolve()
    if Path(filename).is_absolute() or not path.is_relative_to(root) or path.suffix.lower() != ".md":
        raise ValueError("contract file must be a Markdown path inside the contract directory")
    return ContractRef(version, path)


def load_clauses(contract: ContractRef) -> tuple[Clause, ...]:
    text = contract.path.read_text(encoding="utf-8")
    headings = list(HEADING.finditer(text))
    if not headings:
        raise ValueError("no contract clauses found")
    # Do not silently ignore a top-level terms section with an unsupported heading.
    if len(re.findall(r"^##[ \t]+", text, re.M)) != len(headings):
        raise ValueError("unsupported contract section heading")
    clauses = {}
    for index, heading in enumerate(headings):
        clause_id, title = heading.groups()
        if clause_id in clauses:
            raise ValueError(f"duplicate clause {clause_id}")
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        body = text[heading.end():end].strip()
        if not body:
            raise ValueError(f"clause {clause_id} missing or empty")
        references = tuple(dict.fromkeys(ref for ref in REFERENCE.findall(body) if ref != clause_id))
        clauses[clause_id] = Clause(clause_id, title.strip(), body, contract, references)
    return tuple(clauses.values())
