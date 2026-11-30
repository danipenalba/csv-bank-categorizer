# csv-bank-categorizer

A Python CLI that reads a bank statement CSV, categorizes each transaction using rules you define in a
TOML file, and prints a monthly summary of expenses, income and balance (as text or JSON).

> Personal analysis tool using fictional sample data. It does not perform any operations or give financial advice.

## Problem

Banks export transactions with hard-to-read descriptions (`SAMPLE SUPERMARKET 0123`). To know where the
money goes each month, you have to classify them by hand. This tool automates that classification with
simple rules that are easy to edit and to keep under version control.

## Usage

Requires Python 3.11 or later and has no external dependencies.

```powershell
pip install -e ".[dev]"      # optional; you can also run with PYTHONPATH=src
csv-bank-categorizer examples/statement.csv --rules examples/rules.toml
csv-bank-categorizer examples/statement.csv --rules examples/rules.toml --format json
```

Without installing: `python -m csv_bank_categorizer examples/statement.csv --rules examples/rules.toml`
with `PYTHONPATH=src`.

### CSV format

A header with the columns `date`, `description` and `amount` is required (any order, case-insensitive).
Negative amount = expense, positive = income.

Options for statements from other banks: `--delimiter ";"`, `--date-format "%d/%m/%Y"`, `--decimal-sep ","`.

### Rules format

```toml
default_category = "Other"

[[rules]]
category = "Groceries"
keywords = ["supermarket"]
```

A rule matches if any of its keywords appears in the description (case-insensitive).
**The first matching rule wins**, so the order in the file matters.

### Example output

```
== 2026-10 ==
  Housing                        650.00
  Groceries                      132.42
  ...
  Total expenses                 892.91
  Income                       1,800.00
  Balance                        907.09
```

## Use as a library

The command line is a thin layer over a small public API, so other front ends (for example a GUI) can
reuse the same core:

```python
from csv_bank_categorizer import CategorizerError, analyze_statement

try:
    report = analyze_statement("examples/statement.csv", "examples/rules.toml")
except CategorizerError as exc:   # invalid CSV, invalid rules or unreadable file
    print(exc)
else:
    for month in report.months:   # MonthSummary: month, expenses_by_category, total_expenses,
        print(month.month, month.balance)  # income, balance
    print(report.transactions[0].category)
```

`build_report(transactions, rules)` does the same from data that is already in memory. All result
objects are immutable dataclasses, and the library never prints or exits the process.

## Technical decisions

- **`Decimal` instead of `float`** for amounts, to avoid rounding errors with money.
- **Rules in TOML**: readable by humans and parsed with `tomllib`, which ships with the standard library
  since Python 3.11, so there are no dependencies.
- **Substring matching, first rule wins**: simple to explain and to debug. A deliberate simplicity choice,
  not the only possible one.
- **Split into modules** (`parser`, `rules`, `report`, `api`, `cli`) built from pure functions, so each
  part is tested on its own. Models are immutable `dataclass`es.
- **A single public API (`api.py`)** returns typed results (`StatementReport`, `MonthSummary`) instead of
  nested dicts, and all input problems derive from one `CategorizerError`, so a front end needs one
  `except` clause. The CLI only handles arguments and output formatting.
- **Clear errors**: the CSV and the rules are validated and the CLI exits with code 2 and a message,
  including the line number when the problem is in a specific row.

## Tests

```powershell
pip install -e ".[dev]"
pytest
```

They cover parsing (European formats, BOM, errors with line numbers), rules (priority, validation), the
monthly summary, and the CLI end to end using the files in `examples/`.

## Limitations

- Substring matching only: no regular expressions, and no rules by amount or date.
- One CSV file per run and a single currency; no currency conversion.
- No duplicate detection and no detection of transfers between your own accounts (they count as
  expense/income).
- Real bank formats vary; this tool assumes the `date,description,amount` header.
- The data in `examples/` is fictional.
