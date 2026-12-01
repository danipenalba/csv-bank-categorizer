"""Preview what changing the rules would do, without touching any data."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from .models import Transaction
from .rules import RuleSet


@dataclass(frozen=True)
class CategoryChange:
    """One transaction whose category differs between two rule sets."""

    transaction: Transaction
    old_category: str
    new_category: str


@dataclass(frozen=True)
class RulesPreview:
    """Effect of replacing one rule set with another on a list of transactions."""

    changes: tuple[CategoryChange, ...]
    total: int  # transactions examined
    uncategorized_before: int
    uncategorized_after: int

    @property
    def changed(self) -> int:
        return len(self.changes)


def preview_rules(
    transactions: Iterable[Transaction], current: RuleSet, proposed: RuleSet
) -> RulesPreview:
    """Compare how `current` and `proposed` categorize the same transactions."""
    items = tuple(transactions)
    changes: list[CategoryChange] = []
    before: Counter[str] = Counter()
    after: Counter[str] = Counter()
    for t in items:
        old = current.categorize(t.description)
        new = proposed.categorize(t.description)
        before[old] += 1
        after[new] += 1
        if old != new:
            changes.append(CategoryChange(t, old, new))
    return RulesPreview(
        changes=tuple(changes),
        total=len(items),
        uncategorized_before=before[current.default_category],
        uncategorized_after=after[proposed.default_category],
    )
