from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from csv_bank_categorizer import CategorizerError, Rule, RuleSet, Transaction
from csv_bank_categorizer.gui.charts_math import bar_lengths, nice_ceiling
from csv_bank_categorizer.gui.session import (
    ImportOptions,
    Session,
    category_totals,
    filter_transactions,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
STATEMENT = EXAMPLES / "statement.csv"
RULES = EXAMPLES / "rules.toml"


def _tx(day: int, desc: str, amount: str, category: str = "", month: int = 1) -> Transaction:
    return Transaction(date(2026, month, day), desc, Decimal(amount), category)


@pytest.fixture()
def session() -> Session:
    s = Session()
    s.open_rules(RULES)
    s.open_statement(STATEMENT)
    return s


def test_filter_by_month_category_and_text():
    txs = [
        _tx(1, "Corner Cafe", "-3", "Food"),
        _tx(2, "Gas", "-30", "Transport"),
        _tx(3, "Cafe Two", "-4", "Food", month=2),
    ]
    assert len(filter_transactions(txs)) == 3
    assert [t.description for t in filter_transactions(txs, month="2026-02")] == ["Cafe Two"]
    assert len(filter_transactions(txs, category="Food")) == 2
    assert len(filter_transactions(txs, text="  CAFE ")) == 2
    assert filter_transactions(txs, month="2026-01", category="Food", text="two") == []


def test_category_totals_only_count_expenses_and_sort_descending():
    txs = [
        _tx(1, "a", "-10", "Food"),
        _tx(2, "b", "-50", "Rent"),
        _tx(3, "c", "-5", "Food"),
        _tx(4, "salary", "1000", "Income"),
        _tx(5, "d", "-7", "Food", month=2),
    ]
    assert category_totals(txs) == [("Rent", Decimal(50)), ("Food", Decimal(22))]
    assert category_totals(txs, "2026-02") == [("Food", Decimal(7))]


def test_session_starts_empty():
    s = Session()
    assert not s.has_statement
    assert s.report.transactions == ()
    assert s.months == []


def test_session_loads_statement_and_rules(session):
    assert session.has_statement
    assert session.months == ["2026-10", "2026-11"]
    assert "Groceries" in session.categories
    assert session.category_totals("2026-11")[0] == ("Housing", Decimal("650.00"))
    assert not session.rules_dirty


def test_open_statement_failure_keeps_previous_data(session, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,description,amount\n2026-13-45,x,1\n", encoding="utf-8")
    before = session.report
    with pytest.raises(CategorizerError):
        session.open_statement(bad)
    assert session.report is before
    assert session.statement_path == STATEMENT


def test_open_statement_with_other_format(tmp_path):
    csv_file = tmp_path / "eu.csv"
    csv_file.write_text("date;description;amount\n05/03/2026;Shop;-1.234,50\n", encoding="utf-8")
    s = Session()
    s.open_statement(csv_file, ImportOptions(";", "%d/%m/%Y", ","))
    assert s.report.transactions[0].amount == Decimal("-1234.50")
    assert s.options.delimiter == ";"


def test_open_rules_failure_keeps_previous_rules(session, tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text("[[rules]]\ncategory = 'x'\n", encoding="utf-8")
    with pytest.raises(CategorizerError):
        session.open_rules(bad)
    assert session.rules_path == RULES
    assert session.rules.default_category == "Other"


def test_set_rules_recomputes_report_and_marks_dirty(session):
    new = RuleSet((Rule("Fun", ("restaurant", "netflix")),), "Other")
    session.set_rules(new)
    assert session.rules_dirty
    assert "Fun" in session.categories
    assert "Groceries" not in session.categories


def test_set_same_rules_is_not_a_change(session):
    session.set_rules(session.rules)
    assert not session.rules_dirty


def test_preview_does_not_modify_the_session(session):
    proposed = RuleSet((Rule("Everything", ("sample",)),), "Other")
    preview = session.preview(proposed)
    assert preview.changed > 0
    assert session.rules != proposed
    assert not session.rules_dirty


def test_save_rules_round_trip(session, tmp_path):
    session.set_rules(RuleSet((Rule("Fun", ("netflix",)),), "Misc"))
    target = tmp_path / "out.toml"
    session.save_rules(target)
    assert not session.rules_dirty
    assert session.rules_path == target
    other = Session()
    other.open_rules(target)
    assert other.rules == session.rules


def test_save_rules_without_path_fails_cleanly():
    with pytest.raises(CategorizerError, match="no rules file"):
        Session().save_rules()


def test_session_exports(session, tmp_path):
    session.export_summary(tmp_path / "s.csv")
    session.export_transactions(tmp_path / "t.csv")
    assert (tmp_path / "s.csv").read_text(encoding="utf-8").startswith("month,kind")
    assert len((tmp_path / "t.csv").read_text(encoding="utf-8").splitlines()) == 15


def test_bar_lengths_scale_to_the_biggest_value():
    assert bar_lengths([Decimal(50), Decimal(100), Decimal(0)], 200) == [100.0, 200.0, 0.0]
    assert bar_lengths([], 100) == []
    assert bar_lengths([Decimal(0)], 100) == [0.0]
    assert bar_lengths([Decimal(5)], 0) == [0.0]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("0", "1"),
        ("0.3", "0.5"),
        ("1", "1"),
        ("1.2", "2"),
        ("3", "5"),
        ("99", "100"),
        ("1800", "2000"),
        ("2600", "5000"),
        ("100", "100"),
    ],
)
def test_nice_ceiling(value, expected):
    assert nice_ceiling(Decimal(value)) == Decimal(expected)
