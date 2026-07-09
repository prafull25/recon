"""MatchingContext — the single mutable object that flows down the
handler chain. Each phase enriches it; the reporter reads from it."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from recon.config import ReconConfig
from recon.matching.candidate import MatchCandidate
from recon.models import Payment, Receivable


@dataclass
class EliminatedCandidate:
    candidate: MatchCandidate
    reason: str


@dataclass
class MatchingContext:
    receivables: Sequence[Receivable]
    payments: Sequence[Payment]
    config: ReconConfig

    # accumulated across phases, keyed by candidate.key for dedup/merge
    candidates: dict = field(default_factory=dict)

    # phase 3 results
    final_matches: list[MatchCandidate] = field(default_factory=list)
    eliminated: list[EliminatedCandidate] = field(default_factory=list)
    unmatched_receivables: list[Receivable] = field(default_factory=list)
    unmatched_payments: list[Payment] = field(default_factory=list)

    def add_candidates(self, new_candidates: Sequence[MatchCandidate]) -> None:
        """Merge candidates in; an already-known pairing unions its sources
        (that overlap is the bidirectional-agreement signal)."""
        for candidate in new_candidates:
            existing = self.candidates.get(candidate.key)
            if existing is None:
                self.candidates[candidate.key] = candidate
            else:
                existing.merge_sources(candidate)

    def candidates_from(self, source: str) -> list[MatchCandidate]:
        return [c for c in self.candidates.values() if source in c.sources]
