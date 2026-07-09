"""Scoring strategies (Strategy pattern).

Each scorer both validates and scores a (receivables, payment) pairing:
it returns None when the pairing violates a hard business rule, otherwise
a Decimal score in [0, 1]. Strategies delegate here, so the business rules
live in exactly one place.

Hard rules enforced:
- payment never exceeds the receivable total (AmountScorer)
- shortfall must be within amount_threshold (AmountScorer)
- payment date within [receivable.date, receivable.date + threshold]
  for EVERY receivable in the combination (DateScorer)
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Optional, Sequence

from recon.config import ReconConfig
from recon.models import Payment, Receivable

ONE = Decimal("1")
ZERO = Decimal("0")


class ScoringStrategy(ABC):
    def __init__(self, config: ReconConfig):
        self._config = config

    @abstractmethod
    def score(
        self, receivables: Sequence[Receivable], payment: Payment
    ) -> Optional[Decimal]:
        """Score in [0, 1], or None if the pairing violates a hard rule."""


class AmountScorer(ScoringStrategy):
    """1.0 for an exact amount match, decaying linearly to 0 at the threshold."""

    def score(
        self, receivables: Sequence[Receivable], payment: Payment
    ) -> Optional[Decimal]:
        total = sum((r.amount for r in receivables), ZERO)
        shortfall = total - payment.amount
        if shortfall < 0:  # payment may never exceed the receivable total
            return None
        if shortfall > self._config.amount_threshold:
            return None
        if shortfall == 0:
            return ONE
        return ONE - (shortfall / self._config.amount_threshold)


class DateScorer(ScoringStrategy):
    """1.0 for a same-day payment, decaying linearly over date_threshold_days.

    For split matches the window must hold for every receivable; the score
    uses the worst (largest) lag in the combination.
    """

    def score(
        self, receivables: Sequence[Receivable], payment: Payment
    ) -> Optional[Decimal]:
        max_lag = 0
        for receivable in receivables:
            lag = (payment.date - receivable.date).days
            if lag < 0:  # payment must be on/after the receivable date
                return None
            if lag > self._config.date_threshold_days:
                return None
            max_lag = max(max_lag, lag)
        if max_lag == 0:
            return ONE
        return ONE - (Decimal(max_lag) / Decimal(self._config.date_threshold_days))


class CompositeScorer:
    """final = amount_weight * amount + date_weight * date (+ bonus), capped at 1."""

    def __init__(self, config: ReconConfig):
        self._weights = config.scoring

    def combine(
        self,
        amount_score: Decimal,
        date_score: Decimal,
        mutual_best: bool = False,
    ) -> Decimal:
        total = (
            self._weights.amount_weight * amount_score
            + self._weights.date_weight * date_score
        )
        if mutual_best:
            total += self._weights.bidirectional_bonus
        return min(total, ONE)
