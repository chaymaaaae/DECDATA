"""In-memory BM25 index for a single applicable contract version."""

import math
import re
from collections import Counter
from unicodedata import normalize

from .models import Clause, SearchHit


def tokens(text: str) -> list[str]:
    folded = normalize("NFKD", text.casefold()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", folded)


class ClauseIndex:
    def __init__(self, clauses: tuple[Clause, ...]):
        if len({clause.contract for clause in clauses}) > 1:
            raise ValueError("a clause index must be scoped to one contract version")
        self._clauses = {clause.clause_id: clause for clause in clauses}
        self._terms = {clause.clause_id: Counter(tokens(f"{clause.title} {clause.text}")) for clause in clauses}
        self._lengths = {key: sum(counts.values()) for key, counts in self._terms.items()}
        self._average_length = max(1, sum(self._lengths.values()) / max(1, len(clauses)))
        self._frequency = Counter(term for counts in self._terms.values() for term in counts)

    def get(self, clause_id: str) -> Clause | None:
        return self._clauses.get(clause_id)

    def search(self, query: str, *, limit: int = 5) -> list[SearchHit]:
        k1, b = 1.5, 0.75
        terms = sorted(set(tokens(query)) & self._frequency.keys())
        hits = []
        for key, counts in self._terms.items():
            length_factor = k1 * (1 - b + b * self._lengths[key] / self._average_length)
            score = 0.0
            for term in terms:
                frequency = counts[term]
                if frequency:
                    df = self._frequency[term]
                    idf = math.log1p((len(self._clauses) - df + 0.5) / (df + 0.5))
                    score += idf * frequency * (k1 + 1) / (frequency + length_factor)
            if score:
                hits.append(SearchHit(self._clauses[key], score))
        return sorted(hits, key=lambda hit: (-hit.score, hit.clause.clause_id))[:max(0, limit)]
