"""Shared test fixtures."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from recon.config import ReconConfig
from recon.models import Invoice, Payment


def make_config(**overrides) -> ReconConfig:
    raw = {
        "amount_threshold": 50.0,
        "date_threshold_days": 30,
        "date_range": {"from": "2026-01-01", "to": "2026-12-31"},
        "max_splits": 2,
        "scoring": {
            "amount_weight": 0.7,
            "date_weight": 0.3,
            "bidirectional_bonus": 0.05,
        },
    }
    raw.update(overrides)
    return ReconConfig.from_dict(raw)


def invoice(id: str, amount: str, on: str, client: str = "C1") -> Invoice:
    return Invoice(id=id, client_id=client, amount=Decimal(amount), date=date.fromisoformat(on))


def payment(id: str, amount: str, on: str, client: str = "C1") -> Payment:
    return Payment(id=id, client_id=client, amount=Decimal(amount), date=date.fromisoformat(on))
