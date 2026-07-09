from __future__ import annotations

import json
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from pathlib import Path

from recon.config import ReconConfig
from recon.models import Payment


class PaymentRepository(ABC):
    @abstractmethod
    def load(self) -> list[Payment]:
        """Return payments within the configured run date range."""


class JsonPaymentRepository(PaymentRepository):
    def __init__(self, path: str | Path, config: ReconConfig):
        self._path = Path(path)
        self._config = config

    def load(self) -> list[Payment]:
        with self._path.open() as fh:
            records = json.load(fh)
        payments = [
            Payment(
                id=str(record["id"]),
                client_id=str(record["client_id"]),
                amount=Decimal(str(record["amount"])),
                date=date.fromisoformat(record["date"]),
            )
            for record in records
        ]
        return [p for p in payments if self._config.date_range.contains(p.date)]
