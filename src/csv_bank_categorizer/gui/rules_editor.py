"""Rules editor: edit the rules in a table and see their effect before applying them."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..errors import CategorizerError
from ..models import Transaction
from ..preview import RulesPreview, preview_rules
from ..rules import RuleSet, parse_rules

MAX_PREVIEW_ROWS = 200


def split_keywords(text: str) -> list[str]:
    """'a, b ,,c' -> ['a', 'b', 'c']."""
    return [part.strip() for part in text.split(",") if part.strip()]


class RulesEditor(QWidget):
    """Edits a `RuleSet`. Emits `applied` with the new rules when the user clicks Apply."""

    applied = Signal(object)  # RuleSet

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._transactions: tuple[Transaction, ...] = ()
        self._current = RuleSet((), "Uncategorized")
        self._loading = False
        self._proposed: RuleSet | None = None

        self.default_edit = QLineEdit()
        self.default_edit.setPlaceholderText("Category for unmatched transactions")

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Category", "Keywords (comma separated)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 180)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(True)

        self.add_button = QPushButton("Add rule")
        self.remove_button = QPushButton("Remove")
        self.up_button = QPushButton("Move up")
        self.down_button = QPushButton("Move down")
        self.apply_button = QPushButton("Apply rules")
        self.revert_button = QPushButton("Discard changes")

        self.message = QLabel()
        self.message.setWordWrap(True)
        self.summary = QLabel()
        self.summary.setWordWrap(True)

        self.preview_table = QTableWidget(0, 4)
        self.preview_table.setHorizontalHeaderLabels(["Date", "Description", "Was", "Becomes"])
        self.preview_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.preview_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )

        top = QHBoxLayout()
        top.addWidget(QLabel("Default category:"))
        top.addWidget(self.default_edit, 1)

        buttons = QHBoxLayout()
        for button in (self.add_button, self.remove_button, self.up_button, self.down_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        buttons.addWidget(self.revert_button)
        buttons.addWidget(self.apply_button)

        hint = QLabel(
            "The first rule whose keyword appears in a description wins, so order matters."
        )
        hint.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(hint)
        layout.addWidget(self.table, 3)
        layout.addLayout(buttons)
        layout.addWidget(self.message)
        layout.addWidget(QLabel("Preview: transactions that would change category"))
        layout.addWidget(self.summary)
        layout.addWidget(self.preview_table, 2)

        self.add_button.clicked.connect(lambda: self.add_rule())
        self.remove_button.clicked.connect(self.remove_selected)
        self.up_button.clicked.connect(lambda: self.move_selected(-1))
        self.down_button.clicked.connect(lambda: self.move_selected(1))
        self.apply_button.clicked.connect(self._apply)
        self.revert_button.clicked.connect(self.revert)
        self.table.itemChanged.connect(lambda _item: self._refresh_preview())
        self.default_edit.textChanged.connect(lambda _text: self._refresh_preview())
        self.load(self._current, ())

    # -- loading ---------------------------------------------------------------------------
    def load(self, rules: RuleSet, transactions: Sequence[Transaction]) -> None:
        """Show `rules` (the active ones) and use `transactions` for the preview."""
        self._loading = True
        try:
            self._current = rules
            self._transactions = tuple(transactions)
            self.default_edit.setText(rules.default_category)
            self.table.setRowCount(0)
            for rule in rules.rules:
                self._append_row(rule.category, ", ".join(rule.keywords))
        finally:
            self._loading = False
        self._refresh_preview()

    def set_transactions(self, transactions: Sequence[Transaction]) -> None:
        """Update the data used by the preview without touching the edited rules."""
        self._transactions = tuple(transactions)
        self._refresh_preview()

    def revert(self) -> None:
        self.load(self._current, self._transactions)

    # -- editing ---------------------------------------------------------------------------
    def _append_row(self, category: str, keywords: str) -> int:
        row = self.table.rowCount()
        self.table.insertRow(row)
        self.table.setItem(row, 0, QTableWidgetItem(category))
        self.table.setItem(row, 1, QTableWidgetItem(keywords))
        return row

    def add_rule(self, category: str = "", keywords: str = "") -> None:
        self._loading = True
        try:
            row = self._append_row(category, keywords)
        finally:
            self._loading = False
        self.table.setCurrentCell(row, 0)
        item = self.table.item(row, 0)
        if item is not None:
            self.table.editItem(item)
        self._refresh_preview()

    def remove_selected(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)
            self._refresh_preview()

    def move_selected(self, delta: int) -> None:
        row = self.table.currentRow()
        target = row + delta
        if row < 0 or not 0 <= target < self.table.rowCount():
            return
        self._loading = True
        try:
            for col in range(2):
                a, b = self.table.takeItem(row, col), self.table.takeItem(target, col)
                self.table.setItem(row, col, b)
                self.table.setItem(target, col, a)
        finally:
            self._loading = False
        self.table.setCurrentCell(target, 0)
        self._refresh_preview()

    # -- state -----------------------------------------------------------------------------
    def build_rules(self) -> RuleSet:
        """The rules as currently edited. Raises `CategorizerError` if they are invalid."""
        raw = []
        for row in range(self.table.rowCount()):
            category = self.table.item(row, 0)
            keywords = self.table.item(row, 1)
            raw.append(
                {
                    "category": category.text() if category else "",
                    "keywords": split_keywords(keywords.text() if keywords else ""),
                }
            )
        return parse_rules({"default_category": self.default_edit.text(), "rules": raw})

    def proposed_rules(self) -> RuleSet | None:
        """The edited rules, or None while they are invalid."""
        return self._proposed

    def preview(self) -> RulesPreview | None:
        if self._proposed is None:
            return None
        return preview_rules(self._transactions, self._current, self._proposed)

    def has_changes(self) -> bool:
        return self._proposed is not None and self._proposed != self._current

    def _refresh_preview(self) -> None:
        if self._loading:
            return
        try:
            self._proposed = self.build_rules()
        except CategorizerError as exc:
            self._proposed = None
            self.message.setText(f"Invalid rules: {exc}")
            self.message.setStyleSheet("color: #D55E00;")
            self.summary.setText("")
            self.preview_table.setRowCount(0)
            self.apply_button.setEnabled(False)
            return

        self.message.setText("")
        self.message.setStyleSheet("")
        self.apply_button.setEnabled(self.has_changes())
        self.revert_button.setEnabled(self.has_changes())
        preview = self.preview()
        assert preview is not None
        if not self._transactions:
            self.summary.setText("Open a statement to see how the rules affect your transactions.")
        else:
            self.summary.setText(
                f"{preview.changed} of {preview.total} transactions would change category. "
                f"Uncategorized: {preview.uncategorized_before} → {preview.uncategorized_after}."
            )
        shown = preview.changes[:MAX_PREVIEW_ROWS]
        self.preview_table.setRowCount(len(shown))
        for i, change in enumerate(shown):
            values = (
                change.transaction.date.isoformat(),
                change.transaction.description,
                change.old_category,
                change.new_category,
            )
            for col, value in enumerate(values):
                self.preview_table.setItem(i, col, QTableWidgetItem(value))
        if preview.changed > MAX_PREVIEW_ROWS:
            self.summary.setText(self.summary.text() + f" Showing the first {MAX_PREVIEW_ROWS}.")

    def _apply(self) -> None:
        if self._proposed is None:
            return
        rules = self._proposed
        self._current = rules
        self.applied.emit(rules)
        self._refresh_preview()
