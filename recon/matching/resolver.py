"""ConflictResolver — phase 3 global assignment.

Greedy, deterministic, transparent: candidates are ranked by final score
and walked best-first; a candidate is accepted only if its payment and
every receivable are still unclaimed. Every rejection is recorded with a
human-readable reason so the manual reviewer sees exactly which stronger
match consumed the resource ("eliminate and print").

Upgrade path (documented, not needed at this scale): replace the greedy
walk with max-weight bipartite matching (Hungarian algorithm) for a
globally optimal assignment.
"""

from __future__ import annotations

from recon.matching.candidate import MatchCandidate
from recon.matching.context import EliminatedCandidate, MatchingContext
from recon.matching.scoring import CompositeScorer


class ConflictResolver:
    def __init__(self, composite_scorer: CompositeScorer):
        self._composite = composite_scorer

    def resolve(self, context: MatchingContext) -> None:
        candidates = list(context.candidates.values())
        self._apply_mutual_best_bonus(candidates)
        candidates.sort(key=self._rank_key)

        claimed_payments: dict[str, MatchCandidate] = {}
        claimed_receivables: dict[str, MatchCandidate] = {}

        for candidate in candidates:
            reason = self._conflict_reason(
                candidate, claimed_payments, claimed_receivables
            )
            if reason is not None:
                context.eliminated.append(EliminatedCandidate(candidate, reason))
                continue
            context.final_matches.append(candidate)
            claimed_payments[candidate.payment_id] = candidate
            for rid in candidate.receivable_ids:
                claimed_receivables[rid] = candidate

        context.unmatched_receivables = [
            r for r in context.receivables if r.id not in claimed_receivables
        ]
        context.unmatched_payments = [
            p for p in context.payments if p.id not in claimed_payments
        ]

    def _apply_mutual_best_bonus(self, candidates: list[MatchCandidate]) -> None:
        """A candidate earns the bonus only when it is the top-ranked option
        from BOTH directions: the payment's best candidate and, for every
        receivable it covers, that receivable's best candidate. (The two
        generation strategies are exhaustive mirrors, so "found by both
        strategies" is true for every candidate and carries no signal.)"""
        for candidate in candidates:
            candidate.final_score = self._composite.combine(
                candidate.amount_score, candidate.date_score
            )

        best_for_payment: dict[str, MatchCandidate] = {}
        best_for_receivable: dict[str, MatchCandidate] = {}
        for candidate in sorted(candidates, key=self._rank_key):
            best_for_payment.setdefault(candidate.payment_id, candidate)
            for rid in candidate.receivable_ids:
                best_for_receivable.setdefault(rid, candidate)

        for candidate in candidates:
            candidate.mutual_best = best_for_payment[
                candidate.payment_id
            ] is candidate and all(
                best_for_receivable[rid] is candidate
                for rid in candidate.receivable_ids
            )
            if candidate.mutual_best:
                candidate.final_score = self._composite.combine(
                    candidate.amount_score, candidate.date_score, mutual_best=True
                )

    @staticmethod
    def _rank_key(candidate: MatchCandidate):
        # best final score first; deterministic tie-breaks: better date
        # proximity, fewer splits, then stable ids
        return (
            -candidate.final_score,
            -candidate.date_score,
            len(candidate.receivable_ids),
            candidate.payment_id,
            candidate.receivable_ids,
        )

    @staticmethod
    def _conflict_reason(
        candidate: MatchCandidate,
        claimed_payments: dict[str, MatchCandidate],
        claimed_receivables: dict[str, MatchCandidate],
    ) -> str | None:
        winner = claimed_payments.get(candidate.payment_id)
        if winner is not None:
            return (
                f"payment {candidate.payment_id} already settled "
                f"{'+'.join(winner.receivable_ids)} "
                f"(higher-scoring match, {winner.final_score:.3f})"
            )
        for rid in candidate.receivable_ids:
            winner = claimed_receivables.get(rid)
            if winner is not None:
                return (
                    f"receivable {rid} already settled by payment "
                    f"{winner.payment_id} "
                    f"(higher-scoring match, {winner.final_score:.3f})"
                )
        return None
