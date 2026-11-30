from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .models import Transaction

REQUIRED_COLUMNS = ("date", "description", "amount")


class ParseError(ValueError):
    """El CSV no tiene el formato esperado."""


def parse_amount(text: str, decimal_sep: str = ".") -> Decimal:
    """Convierte un texto en Decimal. Admite el separador de miles contrario al decimal."""
    cleaned = text.strip().replace(" ", "")
    thousands_sep = "," if decimal_sep == "." else "."
    cleaned = cleaned.replace(thousands_sep, "")
    if decimal_sep != ".":
        cleaned = cleaned.replace(decimal_sep, ".")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ParseError(f"Importe no válido: {text!r}") from exc


def read_transactions(
    path: str | Path,
    *,
    delimiter: str = ",",
    date_format: str = "%Y-%m-%d",
    decimal_sep: str = ".",
) -> list[Transaction]:
    """Lee un CSV con cabecera `date,description,amount` y devuelve los movimientos."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh, delimiter=delimiter)
        fields = [f.strip().lower() for f in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED_COLUMNS if c not in fields]
        if missing:
            raise ParseError(f"Faltan columnas en el CSV: {', '.join(missing)}")

        transactions: list[Transaction] = []
        for line_no, raw in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): (v or "") for k, v in raw.items()}
            try:
                when = datetime.strptime(row["date"].strip(), date_format).date()
            except ValueError as exc:
                raise ParseError(
                    f"Línea {line_no}: fecha no válida {row['date']!r} (formato {date_format})"
                ) from exc
            try:
                amount = parse_amount(row["amount"], decimal_sep)
            except ParseError as exc:
                raise ParseError(f"Línea {line_no}: {exc}") from exc
            transactions.append(
                Transaction(date=when, description=row["description"].strip(), amount=amount)
            )
    return transactions
