# csv-bank-categorizer

Reads a bank statement CSV, categorizes every transaction with rules you define in a TOML file and
summarizes the month: expenses per category, income and balance. It comes in three flavours that share
one core:

- a **desktop panel** (PySide6) to explore transactions, see charts and edit the rules with a live preview;
- a **command line tool** that prints the summary as text or JSON;
- a small **Python library** (`analyze_statement`, ...) if you want to build on top of it.

> Personal analysis tool using fictional sample data. It does not perform any operations or give financial advice.

## Problem

Banks export transactions with hard-to-read descriptions (`SAMPLE SUPERMARKET 0123`). To know where the
money goes each month, you have to classify them by hand. This tool automates that classification with
simple rules that are easy to edit and to keep under version control, and the panel lets you see the
effect of a rule change on your own data *before* you apply it.

## Install and run

Requires Python 3.11 or later. The core and the CLI have no dependencies; the panel needs PySide6.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[gui]"     # use ".[dev]" to also get the test tools
```

Desktop panel (opens the example data straight away):

```powershell
.venv\Scripts\csv-bank-categorizer-gui.exe examples/statement.csv --rules examples/rules.toml
# or: .venv\Scripts\python.exe -m csv_bank_categorizer.gui examples/statement.csv --rules examples/rules.toml
```

Command line:

```powershell
.venv\Scripts\csv-bank-categorizer.exe examples/statement.csv --rules examples/rules.toml
.venv\Scripts\csv-bank-categorizer.exe examples/statement.csv --rules examples/rules.toml --format json
```

Without installing anything, the CLI also runs with `PYTHONPATH=src python -m csv_bank_categorizer ...`.

### Standalone Windows build

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
dist\csv-bank-categorizer\csv-bank-categorizer.exe
```

This uses PyInstaller and produces a self-contained folder (no Python needed on the target machine).

## The desktop panel

| Tab | What it does |
|-----|--------------|
| **Transactions** | Table of categorized transactions. Filter by month, category and a text search; the footer shows how many rows are shown and their net total. |
| **Monthly summary** | Pick a month (or all of them): expenses, income and balance, a table and a bar chart of expenses per category, and an income-vs-expenses chart per month. |
| **Rules** | Edit the default category and the rules (add, remove, reorder). The panel shows how many transactions would change category and lists them, *before* you click **Apply rules**. Invalid rules are explained and cannot be applied. |

File menu: open a statement (a dialog asks for the delimiter, date format and decimal separator, so
statements from other banks work), open or save rules, export the summary (`.csv` or `.json`) and export the
transactions currently shown (`.csv`). You can also drag a `.csv` or `.toml` file onto the window. The title
shows `*` while the rules differ from the file on disk, and closing asks for confirmation.

## CSV format

A header with the columns `date`, `description` and `amount` is required (any order, case-insensitive).
Negative amount = expense, positive = income. Options for other banks: `--delimiter ";"`,
`--date-format "%d/%m/%Y"`, `--decimal-sep ","` (the same options are in the panel's import dialog).

## Rules format

```toml
default_category = "Other"

[[rules]]
category = "Groceries"
keywords = ["supermarket"]
```

A rule matches if any of its keywords appears in the description (case-insensitive).
**The first matching rule wins**, so the order in the file matters. Saving from the panel rewrites the file
in this same format (comments are not preserved).

## Exports

- Summary CSV, long format: `month,kind,category,amount`, where `kind` is `expense`, `total_expenses`,
  `income` or `balance`.
- Summary JSON: the same structure the CLI prints with `--format json`.
- Transactions CSV: `date,description,amount,category`.

## Use as a library

```python
from csv_bank_categorizer import CategorizerError, analyze_statement, preview_rules, load_ruleset

try:
    report = analyze_statement("examples/statement.csv", "examples/rules.toml")
except CategorizerError as exc:   # invalid CSV, invalid rules or unreadable file
    print(exc)
else:
    for month in report.months:   # MonthSummary: month, expenses_by_category, total_expenses,
        print(month.month, month.balance)  # income, balance
    print(report.transactions[0].category)
```

Other entry points: `load_statement`, `load_ruleset`, `build_report`, `preview_rules`, `save_rules`,
`export_summary`, `export_transactions`. All result objects are immutable dataclasses, and the library never
prints or exits the process.

## Technical decisions

- **`Decimal` instead of `float`** for amounts, to avoid rounding errors with money.
- **Rules in TOML**: readable by humans and parsed with `tomllib`, which ships with the standard library
  since Python 3.11, so the core has no dependencies.
- **Substring matching, first rule wins**: simple to explain and to debug. A deliberate simplicity choice,
  not the only possible one.
- **A UI-free core.** `parser`, `rules`, `report`, `preview`, `export` and `api` are pure functions and
  frozen dataclasses. The CLI and the panel are thin layers over `api.py`. All input problems derive from
  one `CategorizerError`, so a front end needs one `except` clause.
- **PySide6 for the panel** (rather than a web UI): one language and one process, a native look, no server
  or browser to run and nothing exposed on the network. It is an optional extra (`[gui]`) so the CLI stays
  dependency-free. The trade-off is a larger packaged app (~100 MB).
- **Logic that is not Qt lives in `gui/session.py`.** `Session` holds the loaded transactions and rules,
  recomputes the report and does the filtering, totals, preview and export. The widgets only display it,
  which is why most of the panel behaviour is tested without any widget at all.
- **Charts drawn with `QPainter`** instead of Qt Charts (which is a separate, heavier package). Bar lengths
  and axis maxima are computed by pure functions (`gui/charts_math.py`) and unit-tested. The palette is
  colour-blind friendly.
- **Preview before apply.** The rules editor builds a candidate `RuleSet` through the same
  `parse_rules` validation the file loader uses, then `preview_rules` compares old and new categories without
  mutating anything. Apply and Save are separate steps, and saving is atomic (temp file + rename).
- **Failed loads change nothing.** Opening a bad CSV or rules file shows the error and keeps the previous data.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m mypy src
```

The suite covers parsing (European formats, BOM, errors with line numbers), rules (priority, validation,
TOML round trip), the monthly summary, exports, the rules preview, the session logic, and the panel itself
driven headless with Qt's `offscreen` platform (filters, summary numbers, rule editing, errors, saving,
exporting, drag and drop, chart painting). GUI tests are skipped automatically when PySide6 is not installed.

## Limitations

- Substring matching only: no regular expressions, and no rules by amount or date.
- One CSV file per run and a single currency; no currency conversion.
- No duplicate detection and no detection of transfers between your own accounts (they count as
  expense/income).
- Real bank formats vary; this tool assumes the `date,description,amount` header.
- Saving rules rewrites the TOML file, so comments in it are lost.
- Single-level undo only through "Discard changes" in the editor; there is no history of applied rules.
- The packaged build is only scripted for Windows and has not been signed.
- The data in `examples/` is fictional.

## License

[MIT](LICENSE)
