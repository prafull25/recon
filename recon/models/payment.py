from __future__ import annotations

from dataclasses import dataclass
from datetime import date as date_type
from decimal import Decimal


@dataclass(frozen=True)
class Payment:
    id: str
    client_id: str
    amount: Decimal
    date: date_type

    def __str__(self) -> str:
        return f"payment:{self.id}"
