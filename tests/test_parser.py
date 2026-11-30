from datetime import date
from decimal import Decimal

import pytest

from csv_bank_categorizer.parser import ParseError, parse_amount, read_transactions


def write(tmp_path, text, name="extracto.csv"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_read_basic(tmp_path):
    path = write(tmp_path, "date,description,amount\n2026-10-01,Nomina,1800.00\n2026-10-02,Alquiler,-650\n")
    txs = read_transactions(path)
    assert [t.amount for t in txs] == [Decimal("1800.00"), Decimal(-650)]
    assert txs[0].date == date(2026, 10, 1)
    assert txs[1].description == "Alquiler"


def test_header_is_case_insensitive_and_bom_tolerated(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes("﻿Date,Description,Amount\n2026-10-01,x,1\n".encode())
    assert len(read_transactions(path)) == 1


def test_european_format(tmp_path):
    path = write(tmp_path, "date;description;amount\n05/10/2026;Compra;-1.234,56\n")
    txs = read_transactions(path, delimiter=";", date_format="%d/%m/%Y", decimal_sep=",")
    assert txs[0].amount == Decimal("-1234.56")
    assert txs[0].date == date(2026, 10, 5)


def test_missing_column(tmp_path):
    path = write(tmp_path, "date,amount\n2026-10-01,1\n")
    with pytest.raises(ParseError, match="description"):
        read_transactions(path)


def test_bad_date_reports_line(tmp_path):
    path = write(tmp_path, "date,description,amount\n2026-10-01,a,1\nno-fecha,b,2\n")
    with pytest.raises(ParseError, match="Línea 3"):
        read_transactions(path)


def test_bad_amount_reports_line(tmp_path):
    path = write(tmp_path, "date,description,amount\n2026-10-01,a,abc\n")
    with pytest.raises(ParseError, match="Línea 2"):
        read_transactions(path)


@pytest.mark.parametrize(
    "text, sep, expected",
    [
        ("1,234.50", ".", "1234.50"),
        ("-12.99", ".", "-12.99"),
        ("1.234,50", ",", "1234.50"),
        (" 7 ", ".", "7"),
    ],
)
def test_parse_amount(text, sep, expected):
    assert parse_amount(text, sep) == Decimal(expected)
