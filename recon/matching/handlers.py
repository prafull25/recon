"""Chain of Responsibility — the three-phase reconciliation pipeline.

Each handler does one phase of work on the shared MatchingContext, asks
the Reporter to print that phase's output, then passes the context on.
The chain is assembled in main.py, so inserting a new phase (an exact-
match fast path, an ML re-scorer, ...) is a single wiring line.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

from recon.matching.context import MatchingContext
from recon.matching.resolver import ConflictResolver
from recon.matching.strategies import MatchingStrategy
from recon.reporting import Reporter


class Handler(ABC):
    def __init__(self) -> None:
        self._next: Optional["Handler"] = None

    def set_next(self, handler: "Handler") -> "Handler":
        self._next = handler
        return handler  # enables a.set_next(b).set_next(c) chaining

    def handle(self, context: MatchingContext) -> MatchingContext:
        self._process(context)
        if self._next is not None:
            return self._next.handle(context)
        return context

    @abstractmethod
    def _process(self, context: MatchingContext) -> None: ...


class PaymentMatchHandler(Handler):
    """Phase 1: payment-based candidate generation."""

    def __init__(self, strategy: MatchingStrategy, reporter: Reporter):
        super().__init__()
        self._strategy = strategy
        self._reporter = reporter

    def _process(self, context: MatchingContext) -> None:
        candidates = self._strategy.generate(context.receivables, context.payments)
        context.add_candidates(candidates)
        self._reporter.report_payment_phase(
            context.candidates_from(self._strategy.name), context
        )


class InvoiceMatchHandler(Handler):
    """Phase 2: invoice-based candidate generation, merged into the pool
    (a pairing found by both strategies unions its sources)."""

    def __init__(self, strategy: MatchingStrategy, reporter: Reporter):
        super().__init__()
        self._strategy = strategy
        self._reporter = reporter

    def _process(self, context: MatchingContext) -> None:
        candidates = self._strategy.generate(context.receivables, context.payments)
        context.add_candidates(candidates)
        self._reporter.report_invoice_phase(
            context.candidates_from(self._strategy.name), context
        )


class ReconciliationHandler(Handler):
    """Phase 3: score composition, ranking, greedy conflict resolution."""

    def __init__(self, resolver: ConflictResolver, reporter: Reporter):
        super().__init__()
        self._resolver = resolver
        self._reporter = reporter

    def _process(self, context: MatchingContext) -> None:
        self._resolver.resolve(context)
        self._reporter.report_final(context)
