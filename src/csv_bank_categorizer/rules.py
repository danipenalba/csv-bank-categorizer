from __future__ import annotations

import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from .errors import CategorizerError
from .models import Transaction


class RulesError(CategorizerError, ValueError):
    """The rules file is not valid."""


@dataclass(frozen=True)
class Rule:
    category: str
    keywords: tuple[str, ...]

    def matches(self, description: str) -> bool:
        text = description.casefold()
        return any(k in text for k in self.keywords)


@dataclass(frozen=True)
class RuleSet:
    rules: tuple[Rule, ...]
    default_category: str = "Uncategorized"

    def categorize(self, description: str) -> str:
        """Return the category of the first matching rule (file order wins)."""
        for rule in self.rules:
            if rule.matches(description):
                return rule.category
        return self.default_category

    def apply(self, transactions: list[Transaction]) -> list[Transaction]:
        return [replace(t, category=self.categorize(t.description)) for t in transactions]


def parse_rules(data: dict) -> RuleSet:
    default = data.get("default_category", "Uncategorized")
    if not isinstance(default, str) or not default.strip():
        raise RulesError("'default_category' must be a non-empty string")

    raw_rules = data.get("rules", [])
    if not isinstance(raw_rules, list):
        raise RulesError("'rules' must be a list of [[rules]] tables")

    rules: list[Rule] = []
    for i, item in enumerate(raw_rules, start=1):
        category = item.get("category") if isinstance(item, dict) else None
        keywords = item.get("keywords") if isinstance(item, dict) else None
        if not isinstance(category, str) or not category.strip():
            raise RulesError(f"Rule {i}: missing 'category'")
        if (
            not isinstance(keywords, list)
            or not keywords
            or not all(isinstance(k, str) and k.strip() for k in keywords)
        ):
            raise RulesError(f"Rule {i}: 'keywords' must be a non-empty list of strings")
        rules.append(Rule(category.strip(), tuple(k.strip().casefold() for k in keywords)))
    return RuleSet(tuple(rules), default.strip())


def load_rules(path: str | Path) -> RuleSet:
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise RulesError(f"Invalid TOML in {path}: {exc}") from exc
    return parse_rules(data)
