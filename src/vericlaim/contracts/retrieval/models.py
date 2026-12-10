from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ContractRef:
    version: str
    path: Path


@dataclass(frozen=True)
class Clause:
    clause_id: str
    title: str
    text: str
    contract: ContractRef
    references: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchHit:
    clause: Clause
    score: float
