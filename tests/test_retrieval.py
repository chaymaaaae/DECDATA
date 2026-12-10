from pathlib import Path

import pytest

from vericlaim.contracts.retrieval.corpus import load_clauses, resolve_contract
from vericlaim.contracts.retrieval.models import ContractRef
from vericlaim.contracts.retrieval.search import ClauseIndex

CONTRACTS = Path(__file__).resolve().parents[1] / "data/synthetic-dataset/contracts"


def test_search_and_exact_lookup_are_version_scoped():
    original = load_clauses(ContractRef("v1", CONTRACTS / "auto-policy-synthetic.md"))
    alternate = load_clauses(ContractRef("v2", CONTRACTS / "auto-policy-synthetic-v2.md"))
    index = ClauseIndex(original)
    assert index.search("mechanical failure exclusion", limit=1)[0].clause.clause_id == "C-02"
    assert index.search("unrelatedterm") == []
    assert index.get("C-06") is None
    assert index.get("C-05").references == ()
    alt = ClauseIndex(alternate)
    assert alt.get("C-05").references == ("C-06",)
    assert "200 EUR" in alt.get("C-06").text
    assert alt.search("parking collision deductible")[0].clause.contract.version == "v2"
    with pytest.raises(ValueError, match="one contract version"):
        ClauseIndex(original + alternate)


def test_duplicate_clause_is_rejected(tmp_path):
    path = tmp_path / "contract.md"
    path.write_text("## Clause C-01 - First\n\nFirst text.\n\n## Clause C-01 - Second\n\nSecond text.\n")
    with pytest.raises(ValueError, match="duplicate clause C-01"):
        load_clauses(ContractRef("test", path))


def test_binding_stays_inside_contract_directory():
    with pytest.raises(ValueError, match="inside the contract directory"):
        resolve_contract({"version": "test", "file": "../other.md"}, CONTRACTS / "auto-policy-synthetic.md")
