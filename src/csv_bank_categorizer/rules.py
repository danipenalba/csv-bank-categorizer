from __future__ import annotations

import tomllib
from dataclasses import dataclass, replace
from pathlib import Path

from .models import Transaction


class RulesError(ValueError):
    """El archivo de reglas no es válido."""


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
    default_category: str = "Sin categoría"

    def categorize(self, description: str) -> str:
        """Devuelve la categoría de la primera regla que coincida (gana el orden del archivo)."""
        for rule in self.rules:
            if rule.matches(description):
                return rule.category
        return self.default_category

    def apply(self, transactions: list[Transaction]) -> list[Transaction]:
        return [replace(t, category=self.categorize(t.description)) for t in transactions]


def parse_rules(data: dict) -> RuleSet:
    default = data.get("default_category", "Sin categoría")
    if not isinstance(default, str) or not default.strip():
        raise RulesError("'default_category' debe ser un texto no vacío")

    raw_rules = data.get("rules", [])
    if not isinstance(raw_rules, list):
        raise RulesError("'rules' debe ser una lista de tablas [[rules]]")

    rules: list[Rule] = []
    for i, item in enumerate(raw_rules, start=1):
        category = item.get("category") if isinstance(item, dict) else None
        keywords = item.get("keywords") if isinstance(item, dict) else None
        if not isinstance(category, str) or not category.strip():
            raise RulesError(f"Regla {i}: falta 'category'")
        if (
            not isinstance(keywords, list)
            or not keywords
            or not all(isinstance(k, str) and k.strip() for k in keywords)
        ):
            raise RulesError(f"Regla {i}: 'keywords' debe ser una lista no vacía de textos")
        rules.append(Rule(category.strip(), tuple(k.strip().casefold() for k in keywords)))
    return RuleSet(tuple(rules), default.strip())


def load_rules(path: str | Path) -> RuleSet:
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except tomllib.TOMLDecodeError as exc:
        raise RulesError(f"TOML no válido en {path}: {exc}") from exc
    return parse_rules(data)
