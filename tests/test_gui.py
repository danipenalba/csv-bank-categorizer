"""Tests of the desktop window, run headless with Qt's offscreen platform."""

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QMimeData, QUrl
from PySide6.QtGui import QCloseEvent, QColor
from PySide6.QtWidgets import QApplication

from csv_bank_categorizer.gui.import_dialog import ImportOptionsDialog
from csv_bank_categorizer.gui.main_window import MainWindow
from csv_bank_categorizer.gui.rules_editor import split_keywords
from csv_bank_categorizer.gui.session import ImportOptions

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
STATEMENT = EXAMPLES / "statement.csv"
RULES = EXAMPLES / "rules.toml"


@pytest.fixture(scope="session")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def window(qapp):
    w = MainWindow()
    w.errors = []
    w.show_error = w.errors.append  # type: ignore[method-assign]
    yield w
    w.session.rules_dirty = False  # never block closing in teardown
    w.close()


@pytest.fixture()
def loaded(window):
    assert window.open_rules(RULES)
    assert window.open_statement(STATEMENT)
    return window


def _rule_rows(window) -> list[tuple[str, str]]:
    table = window.rules_editor.table
    return [(table.item(r, 0).text(), table.item(r, 1).text()) for r in range(table.rowCount())]


def _distinct_colors(widget) -> int:
    image = widget.grab().toImage()
    return len(
        {image.pixel(x, y) for x in range(0, image.width(), 3) for y in range(0, image.height(), 3)}
    )


# -- empty state -----------------------------------------------------------------------------
def test_empty_window_shows_a_hint_and_no_rows(window):
    assert window.tx_model.rowCount() == 0
    assert "Open a statement" in window.tx_info.text()
    assert window.category_chart.items() == []
    assert window.monthly_chart.rows() == []


# -- transactions tab ------------------------------------------------------------------------
def test_loading_populates_transactions_and_title(loaded):
    assert loaded.tx_model.rowCount() == 14
    assert "statement.csv" in loaded.windowTitle()
    assert loaded.tx_info.text().startswith("14 of 14 transactions")
    first = loaded.tx_model.index(0, 0)
    assert loaded.tx_model.data(first) == "2026-10-01"
    assert loaded.tx_model.data(loaded.tx_model.index(1, 3)) == "Housing"
    assert loaded.tx_model.data(loaded.tx_model.index(1, 2)) == "-650.00"


def test_filters_narrow_the_table(loaded):
    loaded.tx_month.setCurrentIndex(loaded.tx_month.findData("2026-11"))
    assert loaded.tx_model.rowCount() == 6
    loaded.tx_category.setCurrentIndex(loaded.tx_category.findData("Groceries"))
    assert loaded.tx_model.rowCount() == 1
    loaded.tx_search.setText("nothing like this")
    assert loaded.tx_model.rowCount() == 0
    assert loaded.tx_info.text().startswith("0 of 14 transactions")


def test_text_search_is_case_insensitive(loaded):
    loaded.tx_search.setText("netflix")
    assert loaded.tx_model.rowCount() == 2


# -- summary tab -----------------------------------------------------------------------------
def test_summary_for_all_months_and_for_one(loaded):
    assert loaded.kpi_expenses.text() == "Expenses: 1,695.65"
    assert loaded.kpi_income.text() == "Income: 3,600.00"
    assert loaded.kpi_balance.text() == "Balance: 1,904.35"
    loaded.sum_month.setCurrentIndex(loaded.sum_month.findData("2026-10"))
    assert loaded.kpi_balance.text() == "Balance: 907.09"
    assert loaded.sum_table.item(0, 0).text() == "Housing"
    assert loaded.sum_table.item(0, 1).text() == "650.00"
    assert loaded.sum_table.item(0, 2).text() == "72.8%"
    assert loaded.category_chart.items()[0][0] == "Housing"


def test_monthly_chart_has_one_row_per_month(loaded):
    labels = [label for label, _income, _expenses in loaded.monthly_chart.rows()]
    assert labels == ["2026-10", "2026-11"]


def test_charts_actually_paint(loaded):
    loaded.tabs.setCurrentIndex(1)
    loaded.resize(900, 650)
    assert _distinct_colors(loaded.category_chart) > 3
    assert _distinct_colors(loaded.monthly_chart) > 3
    empty = MainWindow()
    assert _distinct_colors(empty.category_chart) <= 3  # only the "no data" message


def test_chart_uses_the_expected_series_colors(loaded):
    loaded.monthly_chart.resize(600, 300)
    image = loaded.monthly_chart.grab().toImage()
    colors = {QColor(image.pixel(x, y)).name() for x in range(0, 600, 2) for y in range(0, 300, 2)}
    assert "#0072b2" in colors  # income
    assert "#d55e00" in colors  # expenses


# -- errors ----------------------------------------------------------------------------------
def test_bad_statement_shows_error_and_keeps_data(loaded, tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("date,description,amount\n2026-01-01,x,not-a-number\n", encoding="utf-8")
    assert not loaded.open_statement(bad)
    assert len(loaded.errors) == 1
    assert "Line 2" in loaded.errors[0]
    assert loaded.tx_model.rowCount() == 14


def test_missing_statement_file_shows_error(loaded, tmp_path):
    assert not loaded.open_statement(tmp_path / "nope.csv")
    assert "could not read file" in loaded.errors[0]


def test_bad_rules_file_shows_error_and_keeps_rules(loaded, tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text("this is = not [valid", encoding="utf-8")
    assert not loaded.open_rules(bad)
    assert "Invalid TOML" in loaded.errors[0]
    assert loaded.session.rules.default_category == "Other"


def test_statement_with_wrong_format_can_be_reopened_with_options(window, tmp_path):
    csv_file = tmp_path / "eu.csv"
    csv_file.write_text("date;description;amount\n05/03/2026;Shop;-1.234,50\n", encoding="utf-8")
    assert not window.open_statement(csv_file)  # default options do not fit
    assert window.open_statement(csv_file, ImportOptions(";", "%d/%m/%Y", ","))
    assert window.tx_model.rowCount() == 1


def test_import_dialog_round_trips_options(qapp):
    options = ImportOptions(";", "%d/%m/%Y", ",")
    assert ImportOptionsDialog(options).options() == options
    assert ImportOptionsDialog(ImportOptions()).options() == ImportOptions()


# -- rules editor ----------------------------------------------------------------------------
def test_editor_shows_the_current_rules(loaded):
    assert loaded.rules_editor.default_edit.text() == "Other"
    assert _rule_rows(loaded)[0] == ("Housing", "rent, mortgage")
    assert not loaded.rules_editor.apply_button.isEnabled()


def test_adding_a_rule_previews_its_effect(loaded):
    editor = loaded.rules_editor
    editor.add_rule("Friends", "friend")
    preview = editor.preview()
    assert preview is not None and preview.changed == 1
    assert "1 of 14 transactions would change category" in editor.summary.text()
    assert editor.preview_table.rowCount() == 1
    assert editor.preview_table.item(0, 3).text() == "Friends"
    assert editor.apply_button.isEnabled()
    # nothing was applied yet
    assert "Friends" not in loaded.session.categories


def test_applying_rules_updates_every_view(loaded):
    editor = loaded.rules_editor
    editor.add_rule("Friends", "friend")
    editor.apply_button.click()
    assert "Friends" in loaded.session.categories
    assert loaded.session.rules_dirty
    assert loaded.windowTitle().startswith("statement.csv *")
    assert ("Friends", "friend") in _rule_rows(loaded)
    assert not editor.apply_button.isEnabled()
    loaded.tx_category.setCurrentIndex(loaded.tx_category.findData("Friends"))
    assert loaded.tx_model.rowCount() == 1


def test_invalid_rules_are_reported_and_cannot_be_applied(loaded):
    editor = loaded.rules_editor
    editor.add_rule("", "something")
    assert "Invalid rules" in editor.message.text()
    assert not editor.apply_button.isEnabled()
    assert editor.proposed_rules() is None
    editor.remove_selected()
    assert editor.message.text() == ""


def test_rule_without_keywords_is_invalid(loaded):
    loaded.rules_editor.add_rule("Empty", " , ,")
    assert "keywords" in loaded.rules_editor.message.text()


def test_moving_a_rule_changes_priority(loaded):
    editor = loaded.rules_editor
    before = _rule_rows(loaded)
    editor.table.setCurrentCell(1, 0)
    editor.move_selected(-1)
    after = _rule_rows(loaded)
    assert after[0] == before[1] and after[1] == before[0]
    assert editor.table.currentRow() == 0
    editor.move_selected(-1)  # already at the top: nothing happens
    assert _rule_rows(loaded) == after


def test_priority_change_shows_up_in_the_preview(loaded):
    editor = loaded.rules_editor
    # "Leisure" (netflix, restaurant) and a new catch-all placed before it.
    editor.add_rule("Online", "netflix")
    editor.table.setCurrentCell(editor.table.rowCount() - 1, 0)
    for _ in range(editor.table.rowCount()):
        editor.move_selected(-1)
    assert _rule_rows(loaded)[0][0] == "Online"
    assert editor.preview().changed == 2  # the two Netflix charges


def test_discard_changes_restores_the_applied_rules(loaded):
    editor = loaded.rules_editor
    before = _rule_rows(loaded)
    editor.add_rule("Temp", "temp")
    editor.default_edit.setText("Misc")
    editor.revert_button.click()
    assert _rule_rows(loaded) == before
    assert editor.default_edit.text() == "Other"


def test_opening_a_statement_keeps_pending_rule_edits(loaded):
    loaded.rules_editor.add_rule("Pending", "pending")
    loaded.open_statement(STATEMENT)
    assert ("Pending", "pending") in _rule_rows(loaded)


def test_split_keywords():
    assert split_keywords(" a, b ,,c ,") == ["a", "b", "c"]
    assert split_keywords("  ") == []


# -- saving and exporting ---------------------------------------------------------------------
def test_save_rules_writes_the_applied_rules(loaded, tmp_path):
    loaded.rules_editor.add_rule("Friends", "friend")
    loaded.rules_editor.apply_button.click()
    target = tmp_path / "mine.toml"
    assert loaded.save_rules(target)
    assert not loaded.session.rules_dirty
    assert 'category = "Friends"' in target.read_text(encoding="utf-8")
    assert not loaded.windowTitle().startswith("statement.csv *")


def test_save_is_refused_while_edits_are_pending(loaded, tmp_path):
    loaded.rules_editor.add_rule("Friends", "friend")
    assert not loaded.save_rules(tmp_path / "mine.toml")
    assert "pending" in loaded.errors[0]
    assert not (tmp_path / "mine.toml").exists()


def test_save_to_unwritable_location_shows_error(loaded, tmp_path):
    assert not loaded.save_rules(tmp_path / "missing-dir" / "r.toml")
    assert "could not write" in loaded.errors[0]


def test_export_summary_from_the_window(loaded, tmp_path):
    assert loaded.export_summary(tmp_path / "summary.json")
    assert '"2026-11"' in (tmp_path / "summary.json").read_text(encoding="utf-8")
    assert not loaded.export_summary(tmp_path / "summary.pdf")
    assert "unsupported export format" in loaded.errors[-1]


def test_export_transactions_respects_the_filters(loaded, tmp_path):
    loaded.tx_month.setCurrentIndex(loaded.tx_month.findData("2026-11"))
    assert loaded.export_transactions(tmp_path / "tx.csv")
    lines = (tmp_path / "tx.csv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 + 6


# -- drag and drop and closing ---------------------------------------------------------------
def test_dropping_files_opens_them(window):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QDropEvent

    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(RULES)), QUrl.fromLocalFile(str(STATEMENT))])
    event = QDropEvent(
        QPointF(5, 5),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        QEvent.Type.Drop,
    )
    window.dropEvent(event)
    assert window.session.rules_path == RULES
    assert window.tx_model.rowCount() == 14


def test_closing_with_unsaved_rules_asks_first(loaded):
    loaded.rules_editor.add_rule("Friends", "friend")
    loaded.rules_editor.apply_button.click()
    answers = iter([False, True])
    loaded.ask_discard_rules = lambda: next(answers)  # type: ignore[method-assign]
    first, second = QCloseEvent(), QCloseEvent()
    loaded.closeEvent(first)
    loaded.closeEvent(second)
    assert not first.isAccepted()
    assert second.isAccepted()


def test_closing_without_changes_does_not_ask(loaded):
    loaded.ask_discard_rules = lambda: pytest.fail("should not ask")  # type: ignore[method-assign]
    event = QCloseEvent()
    loaded.closeEvent(event)
    assert event.isAccepted()
