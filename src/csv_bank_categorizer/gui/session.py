"""State behind the desktop window, with no Qt code so it can be unit-tested directly.

A `Session` holds the loaded transactions and the active rules, and recomputes the report when
either one changes. The window only calls these methods and displays the results.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from ..api import build_report, load_ruleset, load_statement
from ..errors import CategorizerError
from ..export import export_summary, export_transactions
from ..models import StatementReport, Transaction
from ..preview import RulesPreview, preview_rules
from ..rules import RuleSet, save_rules

DEFAULT_RULES = RuleSet((), "Uncategorized")


@dataclass(frozen=True)
class ImportOptions:
    """How to read a statement CSV."""

    delimiter: str = ","
    date_format: str = "%Y-%m-%d"
    decimal_sep: str = "."


def filter_transactions(
    transactions: Iterable[Transaction],
    *,
    month: str | None = None,
    category: str | None = None,
    text: str = "",
) -> list[Transaction]:
    """Keep the transactions matching every given filter (None/empty means "no filter")."""
    needle = text.strip().casefold()
    return [
        t
        for t in transactions
        if (month is None or t.month == month)
        and (category is None or t.category == category)
        and (not needle or needle in t.description.casefold())
    ]


def category_totals(
    transactions: Iterable[Transaction], month: str | None = None
) -> list[tuple[str, Decimal]]:
    """Total expenses per category (positive numbers), biggest first; optionally for one month."""
    totals: dict[str, Decimal] = defaultdict(Decimal)
    for t in transactions:
        if t.amount < 0 and (month is None or t.month == month):
            totals[t.category] += -t.amount
    return sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))


class Session:
    """Loaded statement + active rules + the derived report."""

    def __init__(self) -> None:
        self.options = ImportOptions()
        self.statement_path: Path | None = None
        self.rules_path: Path | None = None
        self._raw: tuple[Transaction, ...] = ()
        self._rules: RuleSet = DEFAULT_RULES
        self._report: StatementReport | None = None
        self.rules_dirty = False  # rules changed in memory and not yet saved to a file

    # -- state -----------------------------------------------------------------------------
    @property
    def rules(self) -> RuleSet:
        return self._rules

    @property
    def has_statement(self) -> bool:
        return self.statement_path is not None

    @property
    def report(self) -> StatementReport:
        if self._report is None:
            self._report = build_report(self._raw, self._rules)
        return self._report

    @property
    def categories(self) -> list[str]:
        return sorted({t.category for t in self.report.transactions})

    @property
    def months(self) -> list[str]:
        return [m.month for m in self.report.months]

    # -- loading ---------------------------------------------------------------------------
    def open_statement(self, path: str | Path, options: ImportOptions | None = None) -> None:
        """Load a statement; on error the previous statement stays loaded."""
        opts = options or self.options
        transactions = load_statement(
            path,
            delimiter=opts.delimiter,
            date_format=opts.date_format,
            decimal_sep=opts.decimal_sep,
        )
        self._raw = tuple(transactions)
        self.options = opts
        self.statement_path = Path(path)
        self._report = None

    def open_rules(self, path: str | Path) -> None:
        """Load a rules file; on error the previous rules stay active."""
        self._rules = load_ruleset(path)
        self.rules_path = Path(path)
        self.rules_dirty = False
        self._report = None

    def set_rules(self, rules: RuleSet) -> None:
        """Make `rules` the active rules (not written to disk until `save_rules`)."""
        if rules != self._rules:
            self._rules = rules
            self.rules_dirty = True
            self._report = None

    def save_rules(self, path: str | Path | None = None) -> Path:
        """Write the active rules to `path` (or to the file they came from)."""
        target = Path(path) if path is not None else self.rules_path
        if target is None:
            raise CategorizerError("no rules file selected")
        save_rules(target, self._rules)
        self.rules_path = target
        self.rules_dirty = False
        return target

    # -- derived data ----------------------------------------------------------------------
    def preview(self, proposed: RuleSet) -> RulesPreview:
        """What would change if `proposed` replaced the active rules."""
        return preview_rules(self._raw, self._rules, proposed)

    def filtered(
        self, *, month: str | None = None, category: str | None = None, text: str = ""
    ) -> list[Transaction]:
        return filter_transactions(
            self.report.transactions, month=month, category=category, text=text
        )

    def category_totals(self, month: str | None = None) -> list[tuple[str, Decimal]]:
        return category_totals(self.report.transactions, month)

    # -- export ----------------------------------------------------------------------------
    def export_summary(self, path: str | Path) -> None:
        export_summary(self.report.months, path)

    def export_transactions(
        self, path: str | Path, transactions: Sequence[Transaction] | None = None
    ) -> None:
        export_transactions(
            self.report.transactions if transactions is None else transactions, path
        )
