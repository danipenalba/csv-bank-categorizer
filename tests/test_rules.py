from datetime import date
from decimal import Decimal

import pytest

from csv_bank_categorizer.models import Transaction
from csv_bank_categorizer.rules import RulesError, load_rules, parse_rules


def make_rules():
    return parse_rules(
        {
            "default_category": "Otros",
            "rules": [
                {"category": "Supermercado", "keywords": ["Super", "Mercado"]},
                {"category": "Ocio", "keywords": ["netflix"]},
            ],
        }
    )


def test_match_is_case_insensitive_substring():
    rules = make_rules()
    assert rules.categorize("SUPERMERCADO EJEMPLO") == "Supermercado"
    assert rules.categorize("Pago NetFlix.com") == "Ocio"


def test_default_category():
    assert make_rules().categorize("algo desconocido") == "Otros"


def test_first_rule_wins():
    rules = parse_rules(
        {
            "rules": [
                {"category": "A", "keywords": ["pago"]},
                {"category": "B", "keywords": ["pago netflix"]},
            ]
        }
    )
    assert rules.categorize("pago netflix") == "A"


def test_apply_keeps_other_fields():
    tx = Transaction(date(2026, 10, 1), "NETFLIX", Decimal("-12.99"))
    (out,) = make_rules().apply([tx])
    assert out.category == "Ocio"
    assert out.amount == Decimal("-12.99")
    assert tx.category == ""  # el original no se modifica


@pytest.mark.parametrize(
    "data",
    [
        {"default_category": ""},
        {"rules": "no es una lista"},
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
    path.write_text("esto = = no es toml", encoding="utf-8")
    with pytest.raises(RulesError, match="TOML"):
        load_rules(path)
