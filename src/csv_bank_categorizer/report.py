from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from .models import Transaction

TWOPLACES = Decimal("0.01")


def summarize(transactions: list[Transaction]) -> dict[str, dict]:
    """Agrupa por mes: gastos por categoría, total de gastos, ingresos y balance.

    Los gastos se devuelven como importes positivos. Los meses salen ordenados.
    """
    months: dict[str, dict] = {}
    expenses: dict[str, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    income: dict[str, Decimal] = defaultdict(Decimal)

    for t in transactions:
        if t.amount < 0:
            expenses[t.month][t.category] += -t.amount
        else:
            income[t.month] += t.amount

    for month in sorted(set(expenses) | set(income)):
        by_cat = dict(sorted(expenses[month].items(), key=lambda kv: (-kv[1], kv[0])))
        total_expenses = sum(by_cat.values(), Decimal(0))
        months[month] = {
            "expenses_by_category": by_cat,
            "total_expenses": total_expenses,
            "income": income[month],
            "balance": income[month] - total_expenses,
        }
    return months


def _fmt(value: Decimal) -> str:
    return f"{value.quantize(TWOPLACES):,.2f}"


def format_text(summary: dict[str, dict]) -> str:
    if not summary:
        return "No hay movimientos.\n"
    lines: list[str] = []
    for month, data in summary.items():
        lines.append(f"== {month} ==")
        for category, amount in data["expenses_by_category"].items():
            lines.append(f"  {category:<24} {_fmt(amount):>12}")
        lines.append(f"  {'Total gastos':<24} {_fmt(data['total_expenses']):>12}")
        lines.append(f"  {'Ingresos':<24} {_fmt(data['income']):>12}")
        lines.append(f"  {'Balance':<24} {_fmt(data['balance']):>12}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def to_jsonable(summary: dict[str, dict]) -> dict:
    """Versión serializable a JSON (importes como texto con 2 decimales)."""
    return {
        month: {
            "expenses_by_category": {
                c: str(a.quantize(TWOPLACES)) for c, a in data["expenses_by_category"].items()
            },
            "total_expenses": str(data["total_expenses"].quantize(TWOPLACES)),
            "income": str(data["income"].quantize(TWOPLACES)),
            "balance": str(data["balance"].quantize(TWOPLACES)),
        }
        for month, data in summary.items()
    }
