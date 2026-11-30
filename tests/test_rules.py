from datetime import date
from decimal import Decimal

import pytest

from csv_bank_categorizer.models import Transaction
from csv_bank_categorizer.rules import RulesError, load_rules, parse_rules


def make_rules():
    return parse_rules(
        {
            "default_category": "Other",
            "rules": [
                {"category": "Groceries", "keywords": ["Supermarket", "Grocer"]},
                {"category": "Leisure", "keywords": ["netflix"]},
            ],
        }
    )


def test_match_is_case_insensitive_substring():
    rules = make_rules()
    assert rules.categorize("SAMPLE SUPERMARKET") == "Groceries"
    assert rules.categorize("Payment NetFlix.com") == "Leisure"


def test_default_category():
    assert make_rules().categorize("something unknown") == "Other"


def test_first_rule_wins():
    rules = parse_rules(
        {
            "rules": [
                {"category": "A", "keywords": ["payment"]},
                {"category": "B", "keywords": ["payment netflix"]},
            ]
        }
    )
    assert rules.categorize("payment netflix") == "A"


def test_apply_keeps_other_fields():
    tx = Transaction(date(2026, 10, 1), "NETFLIX", Decimal("-12.99"))
    (out,) = make_rules().apply([tx])
    assert out.category == "Leisure"
    assert out.amount == Decimal("-12.99")
    assert tx.category == ""  # the original is not modified


@pytest.mark.parametrize(
    "data",
    [
        {"default_category": ""},
        {"rules": "not a list"},
        {"rules": [{"keywords": ["x"]}]},
        {"rules": [{"category": "A", "keywords": []}]},
        {"rules": [{"category": "A", "keywords": [1]}]},
    ],
)
def test_invalid_rules(data):
    with pytest.raises(RulesError):
        parse_rules(data)


def test_load_rules_from_file(tmp_path):
    path = tmp_path / "rules.toml"
    path.write_text('[[rules]]\ncategory = "A"\nkeywords = ["x"]\n', encoding="utf-8")
    assert load_rules(path).categorize("xyz") == "A"


def test_load_rules_invalid_toml(tmp_path):
    path = tmp_path / "rules.toml"
    path.write_text("this = = is not toml", encoding="utf-8")
    with pytest.raises(RulesError, match="TOML"):
        load_rules(path)
