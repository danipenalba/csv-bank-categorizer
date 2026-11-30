from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Transaction:
    """Un movimiento bancario. Importe negativo = gasto, positivo = ingreso."""

    date: date
    description: str
    amount: Decimal
    category: str = ""

    @property
    def month(self) -> str:
        return f"{self.date.year:04d}-{self.date.month:02d}"
