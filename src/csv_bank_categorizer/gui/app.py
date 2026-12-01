"""Entry point of the desktop application."""

from __future__ import annotations

import argparse
import sys

from .. import __version__


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csv-bank-categorizer-gui",
        description="Desktop panel to categorize a bank statement CSV and explore the results.",
    )
    p.add_argument("csv", nargs="?", help="Statement CSV to open at startup")
    p.add_argument("--rules", help="Rules file (TOML) to open at startup")
    p.add_argument("--delimiter", default=",", help="CSV column delimiter (default ',')")
    p.add_argument("--date-format", default="%Y-%m-%d", help="Date format (strptime)")
    p.add_argument("--decimal-sep", choices=[".", ","], default=".", help="Decimal separator")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError:
        print(
            'Error: the desktop panel needs PySide6. Install it with: pip install -e ".[gui]"',
            file=sys.stderr,
        )
        return 2

    from .main_window import MainWindow
    from .session import ImportOptions

    app = QApplication(sys.argv[:1])
    app.setApplicationName("CSV Bank Categorizer")
    window = MainWindow()
    if args.rules:
        window.open_rules(args.rules)
    if args.csv:
        window.open_statement(
            args.csv,
            ImportOptions(args.delimiter, args.date_format, args.decimal_sep),
        )
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
