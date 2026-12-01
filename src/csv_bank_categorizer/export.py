"""Export summaries and transactions to CSV or JSON files.

The `*_to_*` functions return text and are pure; `export_summary` and `export_transactions`
write to disk and report problems as `CategorizerError`.
"""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Iterable
from pathlib import Path

from .errors import CategorizerError
from .models import MonthSummary, Transaction
from .report import TWOPLACES, to_jsonable

SUPPORTED_SUMMARY_FORMATS = (".csv", ".json")


def _money(value: object) -> str:
    return str(value.quantize(TWOPLACES))  # type: ignore[attr-defined]


def summary_to_csv(months: Iterable[MonthSummary]) -> str:
    """Long-format CSV: one row per category expense plus total/income/balance rows per month."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["month", "kind", "category", "amount"])
    for m in months:
        for category, amount in m.expenses_by_category.items():
            writer.writerow([m.month, "expense", category, _money(amount)])
        writer.writerow([m.month, "total_expenses", "", _money(m.total_expenses)])
        writer.writerow([m.month, "income", "", _money(m.income)])
        writer.writerow([m.month, "balance", "", _money(m.balance)])
    return out.getvalue()


def summary_to_json(months: Iterable[MonthSummary]) -> str:
    return json.dumps(to_jsonable(months), indent=2, ensure_ascii=False) + "\n"


def transactions_to_csv(transactions: Iterable[Transaction]) -> str:
    """CSV with the original columns plus the assigned category."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["date", "description", "amount", "category"])
    for t in transactions:
        writer.writerow([t.date.isoformat(), t.description, str(t.amount), t.category])
    return out.getvalue()


def _write(path: str | Path, text: str) -> None:
    try:
        Path(path).write_text(text, encoding="utf-8", newline="")
    except OSError as exc:
        raise CategorizerError(f"could not write file: {exc}") from exc


def export_summary(months: Iterable[MonthSummary], path: str | Path) -> None:
    """Write the monthly summary; the format (CSV or JSON) is chosen from the file extension."""
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        _write(path, summary_to_csv(months))
    elif suffix == ".json":
        _write(path, summary_to_json(months))
    else:
        raise CategorizerError(
            f"unsupported export format {suffix!r}; use one of {', '.join(SUPPORTED_SUMMARY_FORMATS)}"
        )


def export_transactions(transactions: Iterable[Transaction], path: str | Path) -> None:
    """Write the categorized transactions as CSV."""
    _write(path, transactions_to_csv(transactions))
