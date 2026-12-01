from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal

from .models import MonthSummary, Transaction, frozen_mapping

TWOPLACES = Decimal("0.01")


def summarize(transactions: Iterable[Transaction]) -> tuple[MonthSummary, ...]:
    """Group by month: expenses per category, total expenses and income.

    Expenses are returned as positive amounts. Months are sorted chronologically.
    """
    expenses: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    income: dict[str, Decimal] = defaultdict(Decimal)

    for t in transactions:
        if t.amount < 0:
            expenses[t.month][t.category] += -t.amount
        else:
            income[t.month] += t.amount

    months: list[MonthSummary] = []
    for month in sorted(set(expenses) | set(income)):
        by_cat = dict(sorted(expenses[month].items(), key=lambda kv: (-kv[1], kv[0])))
        months.append(
            MonthSummary(
                month=month,
                expenses_by_category=frozen_mapping(by_cat),
                total_expenses=sum(by_cat.values(), Decimal(0)),
                income=income[month],
            )
        )
    return tuple(months)


def format_money(value: Decimal) -> str:
    return f"{value.quantize(TWOPLACES):,.2f}"


def format_text(months: Iterable[MonthSummary]) -> str:
    months = tuple(months)
    if not months:
        return "No transactions.\n"
    lines: list[str] = []
    for m in months:
        lines.append(f"== {m.month} ==")
        for category, amount in m.expenses_by_category.items():
            lines.append(f"  {category:<24} {format_money(amount):>12}")
        lines.append(f"  {'Total expenses':<24} {format_money(m.total_expenses):>12}")
        lines.append(f"  {'Income':<24} {format_money(m.income):>12}")
        lines.append(f"  {'Balance':<24} {format_money(m.balance):>12}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def to_jsonable(months: Iterable[MonthSummary]) -> dict:
    """JSON-serializable version keyed by month (amounts as strings with 2 decimals)."""
    return {
        m.month: {
            "expenses_by_category": {
                c: str(a.quantize(TWOPLACES)) for c, a in m.expenses_by_category.items()
            },
            "total_expenses": str(m.total_expenses.quantize(TWOPLACES)),
            "income": str(m.income.quantize(TWOPLACES)),
            "balance": str(m.balance.quantize(TWOPLACES)),
        }
        for m in months
    }
