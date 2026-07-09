"""Abstract receivable — the OCP extension point for Invoice / Bill / ...

All matching, scoring and reporting code depends only on this type.
Introducing a new receivable kind (e.g. Bill) means adding one subclass
and registering it with the ReceivableFactory; no matching code changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Receivable(ABC):
    id: str
    client_id: str
    amount: Decimal
    date: date

    @property
    @abstractmethod
    def kind(self) -> str:
        """Discriminator used by the factory and reports, e.g. 'invoice'."""

    def __str__(self) -> str:
        return f"{self.kind}:{self.id}"
