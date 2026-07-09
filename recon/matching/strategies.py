"""Candidate-generation strategies (Strategy pattern).

PaymentBasedStrategy (phase 1) walks payments and finds the receivable
combinations each payment could settle. InvoiceBasedStrategy (phase 2)
walks receivables and finds the payments that could settle each one.
Both explore the same rule space from opposite directions; a candidate
surfaced by both is a stronger match (bidirectional agreement, phase 3).

Efficiency:
- receivables/payments are indexed by client_id (matching is client-scoped)
- per payment, only receivables inside the valid date window are considered
- combinations are searched over amount-sorted lists with sum-bound pruning,
  so the k-combination scan stops as soon as totals exceed the ceiling
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from decimal import Decimal
from typing import Sequence

from recon.config import ReconConfig
from recon.matching.candidate import MatchCandidate
from recon.matching.scoring import ScoringStrategy
from recon.models import Payment, Receivable


class MatchingStrategy(ABC):
    """Generates MatchCandidates; concrete subclasses set `name` (used as
    the candidate source tag for the bidirectional-agreement signal)."""

    name: str

    def __init__(
        self,
        config: ReconConfig,
        amount_scorer: ScoringStrategy,
        date_scorer: ScoringStrategy,
    ):
        self._config = config
        self._amount_scorer = amount_scorer
        self._date_scorer = date_scorer

    @abstractmethod
    def generate(
        self, receivables: Sequence[Receivable], payments: Sequence[Payment]
    ) -> list[MatchCandidate]: ...

    # ---- shared helpers -------------------------------------------------

    def _in_date_window(self, receivable: Receivable, payment: Payment) -> bool:
        lag = (payment.date - receivable.date).days
        return 0 <= lag <= self._config.date_threshold_days

    def _eligible_for_payment(
        self, receivables: Sequence[Receivable], payment: Payment
    ) -> list[Receivable]:
        return [r for r in receivables if self._in_date_window(r, payment)]

    def _find_combos(
        self,
        eligible: Sequence[Receivable],
        payment: Payment,
        base: Sequence[Receivable] = (),
        max_extra: int | None = None,
    ) -> list[tuple[Receivable, ...]]:
        """All combinations of `eligible` (appended to the mandatory `base`)
        whose total lands in [payment.amount, payment.amount + threshold].

        `eligible` is sorted by amount ascending so a branch is abandoned
        (break) as soon as its running total exceeds the ceiling.
        """
        ceiling = payment.amount + self._config.amount_threshold
        floor = payment.amount
        limit = self._config.max_splits if max_extra is None else len(base) + max_extra
        pool = sorted(eligible, key=lambda r: (r.amount, r.id))
        base_total = sum((r.amount for r in base), Decimal("0"))
        if base_total > ceiling:
            return []

        results: list[tuple[Receivable, ...]] = []
        chosen: list[Receivable] = list(base)

        def extend(start: int, total: Decimal) -> None:
            if chosen and floor <= total <= ceiling:
                results.append(tuple(chosen))
            if len(chosen) >= limit:
                return
            for i in range(start, len(pool)):
                next_total = total + pool[i].amount
                if next_total > ceiling:
                    break  # pool sorted ascending: no later item can fit
                chosen.append(pool[i])
                extend(i + 1, next_total)
                chosen.pop()

        extend(0, base_total)
        return results

    def _build_candidate(
        self, combo: Sequence[Receivable], payment: Payment
    ) -> MatchCandidate | None:
        amount_score = self._amount_scorer.score(combo, payment)
        date_score = self._date_scorer.score(combo, payment)
        if amount_score is None or date_score is None:
            return None
        return MatchCandidate(
            receivable_ids=tuple(r.id for r in combo),
            payment_id=payment.id,
            client_id=payment.client_id,
            amount_score=amount_score,
            date_score=date_score,
            sources={self.name},
        )

    @staticmethod
    def _by_client(items) -> dict[str, list]:
        grouped: dict[str, list] = defaultdict(list)
        for item in items:
            grouped[item.client_id].append(item)
        return grouped


class PaymentBasedStrategy(MatchingStrategy):
    """Phase 1: for each payment, every receivable combination (up to
    max_splits) of the same client that the payment could settle."""

    name = "payment_based"

    def generate(
        self, receivables: Sequence[Receivable], payments: Sequence[Payment]
    ) -> list[MatchCandidate]:
        receivables_by_client = self._by_client(receivables)
        candidates: list[MatchCandidate] = []
        for payment in payments:
            eligible = self._eligible_for_payment(
                receivables_by_client.get(payment.client_id, []), payment
            )
            for combo in self._find_combos(eligible, payment):
                candidate = self._build_candidate(combo, payment)
                if candidate is not None:
                    candidates.append(candidate)
        return candidates


class InvoiceBasedStrategy(MatchingStrategy):
    """Phase 2: for each receivable, every payment that could settle it —
    alone or together with sibling receivables (up to max_splits total)."""

    name = "invoice_based"

    def generate(
        self, receivables: Sequence[Receivable], payments: Sequence[Payment]
    ) -> list[MatchCandidate]:
        payments_by_client = self._by_client(payments)
        receivables_by_client = self._by_client(receivables)
        candidates: list[MatchCandidate] = []
        for anchor in receivables:
            for payment in payments_by_client.get(anchor.client_id, []):
                if not self._in_date_window(anchor, payment):
                    continue
                siblings = [
                    r
                    for r in self._eligible_for_payment(
                        receivables_by_client[anchor.client_id], payment
                    )
                    if r.id != anchor.id
                ]
                combos = self._find_combos(siblings, payment, base=(anchor,))
                for combo in combos:
                    candidate = self._build_candidate(combo, payment)
                    if candidate is not None:
                        candidates.append(candidate)
        return candidates
