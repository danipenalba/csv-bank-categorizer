import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from csv_bank_categorizer.cli import main
from csv_bank_categorizer.models import Transaction
from csv_bank_categorizer.report import format_text, summarize, to_jsonable

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def tx(d, desc, amount, cat):
    return Transaction(d, desc, Decimal(amount), cat)


def test_summarize_groups_by_month_and_category():
    txs = [
        tx(date(2026, 11, 3), "a", "-10.50", "Comida"),
        tx(date(2026, 10, 1), "b", "-5", "Ocio"),
        tx(date(2026, 10, 2), "c", "-20", "Comida"),
        tx(date(2026, 10, 3), "d", "100", "Nomina"),
    ]
    summary = summarize(txs)
    assert list(summary) == ["2026-10", "2026-11"]
    octo = summary["2026-10"]
    assert octo["expenses_by_category"] == {"Comida": Decimal(20), "Ocio": Decimal(5)}
    assert octo["total_expenses"] == Decimal(25)
    assert octo["income"] == Decimal(100)
    assert octo["balance"] == Decimal(75)
    assert summary["2026-11"]["balance"] == Decimal("-10.50")


def test_empty_summary():
    assert summarize([]) == {}
    assert format_text({}) == "No hay movimientos.\n"


def test_format_text_has_totals():
    out = format_text(summarize([tx(date(2026, 10, 1), "a", "-1234.5", "Comida")]))
    assert "== 2026-10 ==" in out
    assert "1,234.50" in out
    assert "Balance" in out


def test_jsonable_uses_two_decimals():
    data = to_jsonable(summarize([tx(date(2026, 10, 1), "a", "-5", "Ocio")]))
    assert data["2026-10"]["total_expenses"] == "5.00"
    json.dumps(data)  # debe ser serializable


def test_cli_text_with_examples(capsys):
    code = main([str(EXAMPLES / "extracto.csv"), "--rules", str(EXAMPLES / "rules.toml")])
    out = capsys.readouterr().out
    assert code == 0
    assert "== 2026-10 ==" in out and "== 2026-11 ==" in out
    assert "Vivienda" in out


def test_cli_json_with_examples(capsys):
    code = main(
        [str(EXAMPLES / "extracto.csv"), "--rules", str(EXAMPLES / "rules.toml"), "--format", "json"]
    )
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    # 650 alquiler + 54.30 + 78.12 supermercado + 12.99 + 32.50 + 45 + 20 = 892.91
    assert data["2026-10"]["total_expenses"] == "892.91"
    assert data["2026-10"]["expenses_by_category"]["Otros"] == "20.00"
    assert data["2026-10"]["income"] == "1800.00"


def test_cli_missing_file(capsys):
    code = main(["no-existe.csv", "--rules", str(EXAMPLES / "rules.toml")])
    assert code == 2
    assert "Error" in capsys.readouterr().err


def test_cli_bad_rules(tmp_path, capsys):
    bad = tmp_path / "rules.toml"
    bad.write_text("[[rules]]\ncategory = 'A'\n", encoding="utf-8")
    code = main([str(EXAMPLES / "extracto.csv"), "--rules", str(bad)])
    assert code == 2
    assert "keywords" in capsys.readouterr().err
