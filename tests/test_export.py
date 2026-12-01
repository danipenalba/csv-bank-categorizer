import csv
import io
import json
from pathlib import Path

import pytest

from csv_bank_categorizer import (
    CategorizerError,
    analyze_statement,
    export_summary,
    export_transactions,
)
from csv_bank_categorizer.export import summary_to_csv, transactions_to_csv

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture()
def report():
    return analyze_statement(EXAMPLES / "statement.csv", EXAMPLES / "rules.toml")


def test_summary_csv_is_long_format(report):
    rows = list(csv.DictReader(io.StringIO(summary_to_csv(report.months))))
    assert rows[0].keys() == {"month", "kind", "category", "amount"}
    october = [r for r in rows if r["month"] == "2026-10"]
    kinds = {r["kind"] for r in october}
    assert kinds == {"expense", "total_expenses", "income", "balance"}
    balance = next(r for r in october if r["kind"] == "balance")
    assert balance["amount"] == "907.09"
    housing = next(r for r in october if r["category"] == "Housing")
    assert housing["amount"] == "650.00"


def test_export_summary_json_matches_cli_json(report, tmp_path):
    target = tmp_path / "summary.json"
    export_summary(report.months, target)
    data = json.loads(target.read_text(encoding="utf-8"))
    assert data["2026-10"]["balance"] == "907.09"


def test_export_summary_csv_file(report, tmp_path):
    target = tmp_path / "summary.csv"
    export_summary(report.months, target)
    assert target.read_text(encoding="utf-8").startswith("month,kind,category,amount\n")


def test_export_summary_rejects_unknown_extension(report, tmp_path):
    with pytest.raises(CategorizerError, match="unsupported export format"):
        export_summary(report.months, tmp_path / "summary.xlsx")


def test_export_reports_unwritable_path(report, tmp_path):
    with pytest.raises(CategorizerError, match="could not write"):
        export_summary(report.months, tmp_path / "missing-dir" / "summary.csv")


def test_transactions_csv_round_trips_with_quoting(report):
    text = transactions_to_csv(report.transactions)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == len(report.transactions)
    assert rows[0]["category"] == report.transactions[0].category
    assert rows[0]["date"] == report.transactions[0].date.isoformat()


def test_transactions_csv_quotes_commas():
    from datetime import date
    from decimal import Decimal

    from csv_bank_categorizer import Transaction

    tx = Transaction(date(2026, 1, 1), 'Shop, "big" one', Decimal("-1.00"), "Other")
    rows = list(csv.DictReader(io.StringIO(transactions_to_csv([tx]))))
    assert rows[0]["description"] == 'Shop, "big" one'


def test_export_transactions_writes_file(report, tmp_path):
    target = tmp_path / "tx.csv"
    export_transactions(report.transactions, target)
    assert target.read_text(encoding="utf-8").splitlines()[0] == "date,description,amount,category"
