from __future__ import annotations

from dataclasses import dataclass

from recon.models.receivable import Receivable


@dataclass(frozen=True)
class Invoice(Receivable):
    KIND = "invoice"

    @property
    def kind(self) -> str:
        return self.KIND
