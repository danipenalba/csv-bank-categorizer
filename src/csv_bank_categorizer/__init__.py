"""Categorize bank statement CSV files with configurable rules.

Typical use::

    from csv_bank_categorizer import analyze_statement

    report = analyze_statement("statement.csv", "rules.toml")
    for month in report.months:
        print(month.month, month.balance)
"""

from .api import analyze_statement, build_report, load_ruleset, load_statement
from .errors import CategorizerError
from .export import export_summary, export_transactions
from .models import MonthSummary, StatementReport, Transaction
from .parser import ParseError
from .preview import CategoryChange, RulesPreview, preview_rules
from .rules import Rule, RulesError, RuleSet, dump_rules, load_rules, parse_rules, save_rules

__version__ = "0.2.0"

__all__ = [
    "CategorizerError",
    "CategoryChange",
    "MonthSummary",
    "ParseError",
    "Rule",
    "RuleSet",
    "RulesError",
    "RulesPreview",
    "StatementReport",
    "Transaction",
    "analyze_statement",
    "build_report",
    "dump_rules",
    "export_summary",
    "export_transactions",
    "load_rules",
    "load_ruleset",
    "load_statement",
    "parse_rules",
    "preview_rules",
    "save_rules",
]
