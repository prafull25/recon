"""Composition root — the only module that knows concrete classes.

Wires config → repositories → scorers → strategies → handler chain →
reporter, then runs the pipeline. Everything else depends on abstractions.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in (None, ""):  # ran as `python main.py` from inside recon/
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from recon.config import ReconConfig
from recon.matching import (
    AmountScorer,
    CompositeScorer,
    ConflictResolver,
    DateScorer,
    InvoiceBasedStrategy,
    InvoiceMatchHandler,
    MatchingContext,
    PaymentBasedStrategy,
    PaymentMatchHandler,
    ReconciliationHandler,
)
from recon.reporting import ConsoleReporter
from recon.repositories import JsonPaymentRepository, JsonReceivableRepository


def build_pipeline(config: ReconConfig, reporter) -> PaymentMatchHandler:
    amount_scorer = AmountScorer(config)
    date_scorer = DateScorer(config)
    composite_scorer = CompositeScorer(config)

    phase1 = PaymentMatchHandler(
        PaymentBasedStrategy(config, amount_scorer, date_scorer), reporter
    )
    phase2 = InvoiceMatchHandler(
        InvoiceBasedStrategy(config, amount_scorer, date_scorer), reporter
    )
    phase3 = ReconciliationHandler(ConflictResolver(composite_scorer), reporter)

    phase1.set_next(phase2).set_next(phase3)
    return phase1


def run(config_path: str, invoices_path: str, payments_path: str) -> MatchingContext:
    config = ReconConfig.from_file(config_path)
    receivables = JsonReceivableRepository(invoices_path, config).load()
    payments = JsonPaymentRepository(payments_path, config).load()

    context = MatchingContext(receivables=receivables, payments=payments, config=config)
    pipeline = build_pipeline(config, ConsoleReporter())
    return pipeline.handle(context)


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Payment reconciliation")
    parser.add_argument("--config", default=str(root / "config.json"))
    parser.add_argument("--invoices", default=str(root / "data" / "invoices.json"))
    parser.add_argument("--payments", default=str(root / "data" / "payments.json"))
    args = parser.parse_args()
    run(args.config, args.invoices, args.payments)


if __name__ == "__main__":
    main()
