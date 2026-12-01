"""Main window: transactions, monthly summary and rules editor on top of a `Session`."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QDragEnterEvent, QDropEvent, QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..errors import CategorizerError
from ..report import format_money
from ..rules import RuleSet
from .charts import CategoryBarChart, MonthlyBarChart
from .import_dialog import ImportOptionsDialog
from .rules_editor import RulesEditor
from .session import ImportOptions, Session
from .table_model import TransactionsModel

ALL = None  # combo-box user data meaning "no filter"
CSV_FILTER = "CSV files (*.csv *.txt);;All files (*)"
RULES_FILTER = "Rules (*.toml);;All files (*)"
SUMMARY_FILTER = "CSV (*.csv);;JSON (*.json)"


def _fill_combo(combo: QComboBox, all_label: str, values: list[str]) -> None:
    """Replace the items of `combo`, keeping the current selection when it still exists."""
    previous = combo.currentData()
    combo.blockSignals(True)
    combo.clear()
    combo.addItem(all_label, ALL)
    for value in values:
        combo.addItem(value, value)
    index = combo.findData(previous) if previous is not None else 0
    combo.setCurrentIndex(max(index, 0))
    combo.blockSignals(False)


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None) -> None:
        super().__init__()
        self.session = session or Session()
        self.resize(1000, 700)
        self.setAcceptDrops(True)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self.tabs.addTab(self._build_transactions_tab(), "Transactions")
        self.tabs.addTab(self._build_summary_tab(), "Monthly summary")
        self.rules_editor = RulesEditor()
        self.rules_editor.applied.connect(self._on_rules_applied)
        self.tabs.addTab(self.rules_editor, "Rules")

        self._build_actions()
        self.refresh()

    # -- dialogs (separate methods so tests can replace them) -------------------------------
    def show_error(self, message: str) -> None:
        QMessageBox.critical(self, "Error", message)

    def ask_discard_rules(self) -> bool:
        answer = QMessageBox.question(
            self,
            "Unsaved rules",
            "The rules were changed and not saved to a file. Close anyway?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    # -- building the UI --------------------------------------------------------------------
    def _build_actions(self) -> None:
        menu = self.menuBar().addMenu("&File")

        def add(text: str, slot, shortcut: QKeySequence | QKeySequence.StandardKey | None = None):
            action = QAction(text, self)
            if shortcut is not None:
                action.setShortcut(shortcut)
            action.triggered.connect(slot)
            menu.addAction(action)
            return action

        add("&Open statement…", self.choose_statement, QKeySequence.StandardKey.Open)
        add("Open &rules…", self.choose_rules, QKeySequence("Ctrl+Shift+O"))
        menu.addSeparator()
        add("&Save rules", self.save_rules_clicked, QKeySequence.StandardKey.Save)
        add("Save rules &as…", self.choose_save_rules_as, QKeySequence("Ctrl+Shift+S"))
        menu.addSeparator()
        add("Export &summary…", self.choose_export_summary)
        add("Export &transactions…", self.choose_export_transactions)
        menu.addSeparator()
        add("&Quit", self.close, QKeySequence.StandardKey.Quit)

    def _build_transactions_tab(self) -> QWidget:
        self.tx_month = QComboBox()
        self.tx_category = QComboBox()
        self.tx_search = QLineEdit()
        self.tx_search.setPlaceholderText("Search description…")
        self.tx_search.setClearButtonEnabled(True)
        self.tx_info = QLabel()
        self.tx_model = TransactionsModel(self)
        self.tx_view = QTableView()
        self.tx_view.setModel(self.tx_model)
        self.tx_view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tx_view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tx_view.setAlternatingRowColors(True)
        self.tx_view.verticalHeader().setVisible(False)
        header = self.tx_view.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (0, 2, 3):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Month"))
        filters.addWidget(self.tx_month)
        filters.addWidget(QLabel("Category"))
        filters.addWidget(self.tx_category)
        filters.addWidget(self.tx_search, 1)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(filters)
        layout.addWidget(self.tx_view, 1)
        layout.addWidget(self.tx_info)

        self.tx_month.currentIndexChanged.connect(self._refresh_transactions)
        self.tx_category.currentIndexChanged.connect(self._refresh_transactions)
        self.tx_search.textChanged.connect(self._refresh_transactions)
        return page

    def _build_summary_tab(self) -> QWidget:
        self.sum_month = QComboBox()
        self.kpi_expenses = QLabel()
        self.kpi_income = QLabel()
        self.kpi_balance = QLabel()
        for label in (self.kpi_expenses, self.kpi_income, self.kpi_balance):
            label.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.sum_table = QTableWidget(0, 3)
        self.sum_table.setHorizontalHeaderLabels(["Category", "Expenses", "Share"])
        self.sum_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.sum_table.verticalHeader().setVisible(False)
        self.sum_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.category_chart = CategoryBarChart()
        self.monthly_chart = MonthlyBarChart()

        top = QHBoxLayout()
        top.addWidget(QLabel("Month"))
        top.addWidget(self.sum_month)
        top.addSpacing(20)
        for label in (self.kpi_expenses, self.kpi_income, self.kpi_balance):
            top.addWidget(label)
            top.addSpacing(16)
        top.addStretch(1)

        grid = QGridLayout()
        grid.addWidget(QLabel("<b>Expenses by category</b>"), 0, 0)
        grid.addWidget(QLabel("<b>Income vs. expenses by month</b>"), 0, 1)
        grid.addWidget(self.sum_table, 1, 0)
        grid.addWidget(self.category_chart, 1, 1)
        grid.addWidget(self.monthly_chart, 2, 0, 1, 2)
        grid.setRowStretch(1, 2)
        grid.setRowStretch(2, 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addLayout(top)
        layout.addLayout(grid, 1)
        self.sum_month.currentIndexChanged.connect(self._refresh_summary)
        return page

    # -- refreshing ------------------------------------------------------------------------
    def refresh(self, *, reload_rules: bool = True) -> None:
        """Re-read everything from the session and update every view.

        With `reload_rules=False` the rules editor keeps the edits in progress and only its
        preview is recomputed (used when a new statement is opened).
        """
        months = self.session.months
        categories = self.session.categories
        _fill_combo(self.tx_month, "All months", months)
        _fill_combo(self.tx_category, "All categories", categories)
        _fill_combo(self.sum_month, "All months", months)
        self._refresh_transactions()
        self._refresh_summary()
        if reload_rules:
            self.rules_editor.load(self.session.rules, self.session.report.transactions)
        else:
            self.rules_editor.set_transactions(self.session.report.transactions)
        self._refresh_title()

    def _refresh_title(self) -> None:
        parts = ["CSV Bank Categorizer"]
        if self.session.statement_path is not None:
            parts.insert(0, self.session.statement_path.name)
        if self.session.rules_dirty:
            parts[0] += " *"
        self.setWindowTitle(" – ".join(parts))

    def _refresh_transactions(self) -> None:
        if not self.session.has_statement:
            self.tx_model.set_transactions([])
            self.tx_info.setText(
                "Open a statement with File → Open statement…, or drop a CSV file here."
            )
            return
        shown = self.session.filtered(
            month=self.tx_month.currentData(),
            category=self.tx_category.currentData(),
            text=self.tx_search.text(),
        )
        self.tx_model.set_transactions(shown)
        net = sum((t.amount for t in shown), Decimal(0))
        total = len(self.session.report.transactions)
        self.tx_info.setText(f"{len(shown)} of {total} transactions • net {format_money(net)}")

    def _refresh_summary(self) -> None:
        report = self.session.report
        month = self.sum_month.currentData()
        if month is None:
            selected = report.months
        else:
            selected = tuple(m for m in report.months if m.month == month)
        expenses = sum((m.total_expenses for m in selected), Decimal(0))
        income = sum((m.income for m in selected), Decimal(0))
        self.kpi_expenses.setText(f"Expenses: {format_money(expenses)}")
        self.kpi_income.setText(f"Income: {format_money(income)}")
        self.kpi_balance.setText(f"Balance: {format_money(income - expenses)}")

        totals = self.session.category_totals(month)
        self.category_chart.set_items(totals)
        self.sum_table.setRowCount(len(totals))
        grand_total = sum((v for _, v in totals), Decimal(0))
        for row, (category, amount) in enumerate(totals):
            share = f"{amount / grand_total * 100:.1f}%" if grand_total else ""
            cells = (category, format_money(amount), share)
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col > 0:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                self.sum_table.setItem(row, col, item)
        self.monthly_chart.set_months(
            [(m.month, m.income, m.total_expenses) for m in report.months]
        )

    # -- actions: open ---------------------------------------------------------------------
    def choose_statement(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open statement", "", CSV_FILTER)
        if not path:
            return
        dialog = ImportOptionsDialog(self.session.options, self)
        if dialog.exec():
            self.open_statement(path, dialog.options())

    def choose_rules(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open rules", "", RULES_FILTER)
        if path:
            self.open_rules(path)

    def open_statement(self, path: str | Path, options: ImportOptions | None = None) -> bool:
        """Load a statement; show an error and keep the previous one if it fails."""
        try:
            self.session.open_statement(path, options)
        except CategorizerError as exc:
            self.show_error(f"Could not open the statement:\n{exc}")
            return False
        self.refresh(reload_rules=False)
        self.statusBar().showMessage(
            f"Loaded {len(self.session.report.transactions)} transactions from {Path(path).name}",
            5000,
        )
        return True

    def open_rules(self, path: str | Path) -> bool:
        try:
            self.session.open_rules(path)
        except CategorizerError as exc:
            self.show_error(f"Could not open the rules:\n{exc}")
            return False
        self.refresh()
        self.statusBar().showMessage(f"Loaded rules from {Path(path).name}", 5000)
        return True

    # -- actions: rules --------------------------------------------------------------------
    def _on_rules_applied(self, rules: RuleSet) -> None:
        self.session.set_rules(rules)
        self.refresh()
        self.statusBar().showMessage("Rules applied", 5000)

    def save_rules_clicked(self) -> None:
        if self.session.rules_path is None:
            self.choose_save_rules_as()
        else:
            self.save_rules(self.session.rules_path)

    def choose_save_rules_as(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Save rules", "rules.toml", RULES_FILTER)
        if path:
            self.save_rules(path)

    def save_rules(self, path: str | Path) -> bool:
        pending = self.rules_editor.proposed_rules()
        if self.rules_editor.has_changes() and pending is not None:
            self.show_error("Apply or discard the pending rule edits before saving.")
            return False
        try:
            target = self.session.save_rules(path)
        except CategorizerError as exc:
            self.show_error(f"Could not save the rules:\n{exc}")
            return False
        self._refresh_title()
        self.statusBar().showMessage(f"Saved rules to {target.name}", 5000)
        return True

    # -- actions: export -------------------------------------------------------------------
    def choose_export_summary(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export summary", "summary.csv", SUMMARY_FILTER)
        if path:
            self.export_summary(path)

    def choose_export_transactions(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export transactions", "transactions.csv", "CSV (*.csv)"
        )
        if path:
            self.export_transactions(path)

    def export_summary(self, path: str | Path) -> bool:
        try:
            self.session.export_summary(path)
        except CategorizerError as exc:
            self.show_error(f"Could not export the summary:\n{exc}")
            return False
        self.statusBar().showMessage(f"Exported summary to {Path(path).name}", 5000)
        return True

    def export_transactions(self, path: str | Path) -> bool:
        """Export the transactions currently shown (respecting the filters)."""
        try:
            self.session.export_transactions(path, self.tx_model.transactions())
        except CategorizerError as exc:
            self.show_error(f"Could not export the transactions:\n{exc}")
            return False
        self.statusBar().showMessage(f"Exported transactions to {Path(path).name}", 5000)
        return True

    # -- drag and drop & closing -----------------------------------------------------------
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.suffix.lower() == ".toml":
                self.open_rules(path)
            else:
                self.open_statement(path)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self.session.rules_dirty and not self.ask_discard_rules():
            event.ignore()
        else:
            event.accept()
