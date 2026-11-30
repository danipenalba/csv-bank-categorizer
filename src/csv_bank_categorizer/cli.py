from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .parser import ParseError, read_transactions
from .report import format_text, summarize, to_jsonable
from .rules import RulesError, load_rules


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="csv-bank-categorizer",
        description="Categoriza un extracto bancario CSV y muestra un resumen mensual de gastos.",
    )
    p.add_argument("csv", help="Extracto CSV con columnas date,description,amount")
    p.add_argument("--rules", required=True, help="Archivo de reglas en TOML")
    p.add_argument("--format", choices=["text", "json"], default="text", help="Formato de salida")
    p.add_argument("--delimiter", default=",", help="Separador de columnas del CSV (por defecto ',')")
    p.add_argument(
        "--date-format", default="%Y-%m-%d", help="Formato de fecha (strptime, por defecto %%Y-%%m-%%d)"
    )
    p.add_argument(
        "--decimal-sep",
        choices=[".", ","],
        default=".",
        help="Separador decimal de los importes (por defecto '.')",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        rules = load_rules(args.rules)
        transactions = read_transactions(
            args.csv,
            delimiter=args.delimiter,
            date_format=args.date_format,
            decimal_sep=args.decimal_sep,
        )
    except (ParseError, RulesError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"Error: no se pudo leer el archivo: {exc}", file=sys.stderr)
        return 2

    summary = summarize(rules.apply(transactions))
    if args.format == "json":
        print(json.dumps(to_jsonable(summary), indent=2, ensure_ascii=False))
    else:
        print(format_text(summary), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
