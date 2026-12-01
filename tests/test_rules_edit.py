from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from csv_bank_categorizer import (
    CategorizerError,
    Rule,
    RuleSet,
    Transaction,
    dump_rules,
    load_ruleset,
    parse_rules,
    preview_rules,
    save_rules,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def test_dump_then_load_round_trip(tmp_path):
    original = load_ruleset(EXAMPLES / "rules.toml")
    target = tmp_path / "rules.toml"
    save_rules(target, original)
    assert load_ruleset(target) == original


def test_dump_escapes_special_characters():
    rules = RuleSet((Rule('Caf"es', ("a\b", 'ñandú "x"')),), "Other\nline")
    import tomllib

    assert parse_rules(tomllib.loads(dump_rules(rules))) == rules


def test_save_rules_leaves_no_temp_file(tmp_path):
    save_rules(tmp_path / "r.toml", RuleSet((Rule("A", ("a",)),)))
    assert [p.name for p in tmp_path.iterdir()] == ["r.toml"]


def test_save_rules_reports_unwritable_path(tmp_path):
    with pytest.raises(CategorizerError, match="could not write rules"):
        save_rules(tmp_path / "nope" / "r.toml", RuleSet(()))


def test_load_ruleset_missing_file_is_categorizer_error(tmp_path):
    with pytest.raises(CategorizerError, match="could not read"):
        load_ruleset(tmp_path / "missing.toml")


def _tx(desc: str) -> Transaction:
    return Transaction(date(2026, 1, 1), desc, Decimal("-1.00"))


def test_preview_lists_only_changed_transactions():
    txs = [_tx("Corner Cafe"), _tx("Gas Station 7"), _tx("Mystery")]
    current = RuleSet((Rule("Food", ("cafe",)),), "Other")
    proposed = RuleSet((Rule("Food", ("cafe",)), Rule("Transport", ("gas",))), "Other")
    preview = preview_rules(txs, current, proposed)
    assert preview.total == 3
    assert preview.changed == 1
    change = preview.changes[0]
    assert (change.transaction.description, change.old_category, change.new_category) == (
        "Gas Station 7",
        "Other",
        "Transport",
    )
    assert (preview.uncategorized_before, preview.uncategorized_after) == (2, 1)


def test_preview_with_identical_rules_has_no_changes():
    rules = RuleSet((Rule("Food", ("cafe",)),), "Other")
    assert preview_rules([_tx("cafe")], rules, rules).changed == 0


def test_preview_counts_default_category_rename_as_change():
    txs = [_tx("Mystery")]
    preview = preview_rules(txs, RuleSet((), "Other"), RuleSet((), "Misc"))
    assert preview.changed == 1
    assert (preview.uncategorized_before, preview.uncategorized_after) == (1, 1)
