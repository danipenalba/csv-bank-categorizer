from dataclasses import FrozenInstanceError
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

import csv_bank_categorizer as cbc
from csv_bank_categorizer import (
    CategorizerError,
    ParseError,
    Rule,
    RulesError,
    RuleSet,
    Transaction,
    analyze_statement,
    build_report,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
STATEMENT = EXAMPLES / "statement.csv"
RULES = EXAMPLES / "rules.toml"


def test_analyze_statement_returns_categorized_report():
    report = analyze_statement(STATEMENT, RULES)
    assert report.transactions
    assert all(t.category for t in report.transactions)
    assert [m.month for m in report.months] == ["2026-10", "2026-11"]
    october = report.months[0]
    assert october.total_expenses == Decimal("892.91")
    assert october.income == Decimal("1800.00")
    assert october.balance == Decimal("907.09")
    assert october.expenses_by_category["Other"] == Decimal("20.00")


def test_build_report_with_in_memory_data():
    rules = RuleSet((Rule("Food", ("cafe",)),), default_category="Other")
    txs = [
        Transaction(date(2026, 1, 5), "Corner Cafe", Decimal("-3.50")),
        Transaction(date(2026, 1, 6), "Mystery", Decimal(-1)),
    ]
    report = build_report(txs, rules)
    assert [t.category for t in report.transactions] == ["Food", "Other"]
    assert dict(report.months[0].expenses_by_category) == {
        "Food": Decimal("3.50"),
        "Other": Decimal(1),
    }


def test_input_transactions_are_not_modified():
    tx = Transaction(date(2026, 1, 5), "Corner Cafe", Decimal("-3.50"))
    build_report([tx], RuleSet((Rule("Food", ("cafe",)),)))
    assert tx.category == ""


def test_results_are_immutable():
    report = analyze_statement(STATEMENT, RULES)
    with pytest.raises(FrozenInstanceError):
        report.months = ()  # type: ignore[misc]
    with pytest.raises(TypeError):
        report.months[0].expenses_by_category["Hacked"] = Decimal(1)  # type: ignore[index]


def test_missing_file_raises_categorizer_error(tmp_path):
    with pytest.raises(CategorizerError, match="could not read file"):
        analyze_statement(tmp_path / "missing.csv", RULES)
    with pytest.raises(CategorizerError):
        analyze_statement(STATEMENT, tmp_path / "missing.toml")


def test_invalid_input_errors_share_one_base_class(tmp_path):
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("date,description,amount\n2026-01-01,x,abc\n", encoding="utf-8")
    with pytest.raises(ParseError):
        analyze_statement(bad_csv, RULES)

    bad_rules = tmp_path / "bad.toml"
    bad_rules.write_text("[[rules]]\ncategory = 'A'\n", encoding="utf-8")
    with pytest.raises(RulesError):
        analyze_statement(STATEMENT, bad_rules)

    # Both are also ValueError, so earlier callers keep working.
    assert issubclass(ParseError, CategorizerError) and issubclass(ParseError, ValueError)
    assert issubclass(RulesError, CategorizerError) and issubclass(RulesError, ValueError)


def test_parsing_options_are_forwarded(tmp_path):
    csv_file = tmp_path / "eu.csv"
    csv_file.write_text(
        "date;description;amount\n05/01/2026;CAFE;-1.234,50\n", encoding="utf-8"
    )
    report = analyze_statement(
        csv_file, RULES, delimiter=";", date_format="%d/%m/%Y", decimal_sep=","
    )
    assert report.months[0].total_expenses == Decimal("1234.50")


def test_public_names_are_exported():
    for name in cbc.__all__:
        assert hasattr(cbc, name)
