"""Loading receivables.

ReceivableFactory is a type registry: each JSON record carries a "type"
field and the factory builds the right Receivable subclass. Registering
Bill later is one line — no loader or matching code changes (OCP).
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Type

from recon.config import ReconConfig
from recon.models import Invoice, Receivable


class ReceivableFactory:
    _registry: dict[str, Type[Receivable]] = {}

    @classmethod
    def register(cls, kind: str, receivable_cls: Type[Receivable]) -> None:
        cls._registry[kind] = receivable_cls

    @classmethod
    def create(cls, record: dict) -> Receivable:
        kind = record.get("type", Invoice.KIND)
        receivable_cls = cls._registry.get(kind)
        if receivable_cls is None:
            raise ValueError(
                f"Unknown receivable type '{kind}'. "
                f"Registered types: {sorted(cls._registry)}"
            )
        return receivable_cls(
            id=str(record["id"]),
            client_id=str(record["client_id"]),
            amount=Decimal(str(record["amount"])),
            date=date.fromisoformat(record["date"]),
        )


ReceivableFactory.register(Invoice.KIND, Invoice)


class ReceivableRepository(ABC):
    @abstractmethod
    def load(self) -> list[Receivable]:
        """Return receivables within the configured run date range."""


class JsonReceivableRepository(ReceivableRepository):
    def __init__(self, path: str | Path, config: ReconConfig):
        self._path = Path(path)
        self._config = config

    def load(self) -> list[Receivable]:
        with self._path.open() as fh:
            records = json.load(fh)
        receivables = [ReceivableFactory.create(record) for record in records]
        return [r for r in receivables if self._config.date_range.contains(r.date)]
