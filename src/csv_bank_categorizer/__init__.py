"""Categorize bank statement CSV files with configurable rules.

Typical use::

    from csv_bank_categorizer import analyze_statement

    report = analyze_statement("statement.csv", "rules.toml")
    for month in report.months:
        print(month.month, month.balance)
"""

from .api import analyze_statement, build_report
from .errors import CategorizerError
from .models import MonthSummary, StatementReport, Transaction
from .parser import ParseError
from .rules import Rule, RulesError, RuleSet, load_rules

__version__ = "0.1.0"

__all__ = [
    "CategorizerError",
    "MonthSummary",
    "ParseError",
    "Rule",
    "RuleSet",
    "RulesError",
    "StatementReport",
    "Transaction",
    "analyze_statement",
    "build_report",
    "load_rules",
]
