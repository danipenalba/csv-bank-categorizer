from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import MappingProxyType


@dataclass(frozen=True)
class Transaction:
    """A bank transaction. Negative amount = expense, positive = income."""

    date: date
    description: str
    amount: Decimal
    category: str = ""

    @property
    def month(self) -> str:
        return f"{self.date.year:04d}-{self.date.month:02d}"


@dataclass(frozen=True)
class MonthSummary:
    """Totals for one calendar month. Expenses are positive amounts."""

    month: str  # "YYYY-MM"
    expenses_by_category: Mapping[str, Decimal]  # sorted by amount, descending
    total_expenses: Decimal
    income: Decimal

    @property
    def balance(self) -> Decimal:
        return self.income - self.total_expenses


@dataclass(frozen=True)
class StatementReport:
    """Result of analysing one statement: categorized transactions and monthly summaries."""

    transactions: tuple[Transaction, ...]
    months: tuple[MonthSummary, ...]


def frozen_mapping(data: dict[str, Decimal]) -> Mapping[str, Decimal]:
    """Read-only view of a dict, so a frozen dataclass really is immutable."""
    return MappingProxyType(dict(data))
