"""MatchCandidate — one possible (payment ↔ receivable combination) pairing.

Keeps the individual amount_score and date_score alongside final_score so
every phase report can show all three. `key` canonicalises the pairing so
candidates discovered by different strategies deduplicate and merge their
`sources` (the bidirectional-agreement signal used in phase 3).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class MatchCandidate:
    receivable_ids: tuple[str, ...]
    payment_id: str
    client_id: str
    amount_score: Decimal
    date_score: Decimal
    sources: set[str] = field(default_factory=set)
    final_score: Decimal = Decimal("0")
    # True when this pairing is BOTH the payment's top-ranked candidate and
    # every involved receivable's top-ranked candidate (set by the resolver).
    # This is the real bidirectional-agreement signal: the two exhaustive
    # strategies always find the same pairings, so mere "found by both"
    # would be trivially true for every candidate.
    mutual_best: bool = False

    def __post_init__(self) -> None:
        self.receivable_ids = tuple(sorted(self.receivable_ids))

    @property
    def key(self) -> tuple[str, tuple[str, ...]]:
        return (self.payment_id, self.receivable_ids)

    def merge_sources(self, other: "MatchCandidate") -> None:
        self.sources |= other.sources
