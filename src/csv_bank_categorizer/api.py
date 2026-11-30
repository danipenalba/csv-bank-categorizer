"""Public entry point of the library: everything a front end (CLI, GUI) needs.

The functions here do no printing and never exit the process. They return plain data objects
and raise `CategorizerError` (or a subclass) when the input is invalid.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .errors import CategorizerError
from .models import StatementReport, Transaction
from .parser import read_transactions
from .report import summarize
from .rules import RuleSet, load_rules


def build_report(transactions: Iterable[Transaction], rules: RuleSet) -> StatementReport:
    """Categorize already-loaded transactions and summarize them by month."""
    categorized = tuple(rules.apply(list(transactions)))
    return StatementReport(transactions=categorized, months=summarize(categorized))


def analyze_statement(
    csv_path: str | Path,
    rules_path: str | Path,
    *,
    delimiter: str = ",",
    date_format: str = "%Y-%m-%d",
    decimal_sep: str = ".",
) -> StatementReport:
    """Read a statement CSV and a TOML rules file and return the categorized report.

    Raises:
        CategorizerError: the CSV or the rules are invalid, or a file cannot be read.
    """
    try:
        rules = load_rules(rules_path)
        transactions = read_transactions(
            csv_path, delimiter=delimiter, date_format=date_format, decimal_sep=decimal_sep
        )
    except OSError as exc:
        raise CategorizerError(f"could not read file: {exc}") from exc
    return build_report(transactions, rules)
