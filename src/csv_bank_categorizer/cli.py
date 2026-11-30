from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .api import analyze_statement
from .errors import CategorizerError
from .report import format_text, to_jsonable


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csv-bank-categorizer",
        description="Categorize a bank statement CSV and print a monthly spending summary.",
    )
    p.add_argument("csv", help="Statement CSV with columns date,description,amount")
    p.add_argument("--rules", required=True, help="Rules file in TOML format")
    p.add_argument("--format", choices=["text", "json"], default="text", help="Output format")
    p.add_argument("--delimiter", default=",", help="CSV column delimiter (default ',')")
    p.add_argument(
        "--date-format", default="%Y-%m-%d", help="Date format (strptime, default %%Y-%%m-%%d)"
    )
    p.add_argument(
        "--decimal-sep",
        choices=[".", ","],
        default=".",
        help="Decimal separator used in amounts (default '.')",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = analyze_statement(
            args.csv,
            args.rules,
            delimiter=args.delimiter,
            date_format=args.date_format,
            decimal_sep=args.decimal_sep,
        )
    except CategorizerError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.format == "json":
        print(json.dumps(to_jsonable(report.months), indent=2, ensure_ascii=False))
    else:
        print(format_text(report.months), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
