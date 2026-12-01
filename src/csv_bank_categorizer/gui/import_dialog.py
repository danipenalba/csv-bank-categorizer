"""Dialog that asks how a statement CSV is formatted."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from .session import ImportOptions

DELIMITERS = {"Comma ( , )": ",", "Semicolon ( ; )": ";", "Tab": "\t", "Pipe ( | )": "|"}
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d.%m.%Y"]
DECIMALS = {"Dot ( . )  e.g. 1,234.56": ".", "Comma ( , )  e.g. 1.234,56": ","}


class ImportOptionsDialog(QDialog):
    def __init__(self, options: ImportOptions, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("CSV format")

        self.delimiter = QComboBox()
        self.delimiter.addItems(list(DELIMITERS))
        self.date_format = QComboBox()
        self.date_format.setEditable(True)
        self.date_format.addItems(DATE_FORMATS)
        self.decimal = QComboBox()
        self.decimal.addItems(list(DECIMALS))

        for label, value in DELIMITERS.items():
            if value == options.delimiter:
                self.delimiter.setCurrentText(label)
        self.date_format.setCurrentText(options.date_format)
        for label, value in DECIMALS.items():
            if value == options.decimal_sep:
                self.decimal.setCurrentText(label)

        form = QFormLayout()
        form.addRow("Column delimiter", self.delimiter)
        form.addRow("Date format", self.date_format)
        form.addRow("Decimal separator", self.decimal)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Open | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def options(self) -> ImportOptions:
        line: QLineEdit | None = self.date_format.lineEdit()
        date_format = (line.text() if line else self.date_format.currentText()).strip()
        return ImportOptions(
            delimiter=DELIMITERS[self.delimiter.currentText()],
            date_format=date_format or "%Y-%m-%d",
            decimal_sep=DECIMALS[self.decimal.currentText()],
        )
