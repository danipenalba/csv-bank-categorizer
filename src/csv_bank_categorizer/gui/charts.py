"""Two small chart widgets drawn with QPainter (no Qt Charts dependency)."""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..report import format_money
from .charts_math import bar_lengths, nice_ceiling

# Colour-blind-friendly palette (Okabe-Ito).
PALETTE = [
    "#0072B2",
    "#E69F00",
    "#009E73",
    "#CC79A7",
    "#56B4E9",
    "#D55E00",
    "#F0E442",
    "#999999",
]
INCOME_COLOR = QColor("#0072B2")
EXPENSE_COLOR = QColor("#D55E00")


class CategoryBarChart(QWidget):
    """Horizontal bars: one per category, labelled with the amount."""

    ROW_HEIGHT = 28

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._items: list[tuple[str, Decimal]] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(140)

    def set_items(self, items: Sequence[tuple[str, Decimal]]) -> None:
        self._items = list(items)
        self.update()

    def items(self) -> list[tuple[str, Decimal]]:
        return list(self._items)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        text_color = self.palette().text().color()
        painter.setPen(text_color)
        area = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if not self._items:
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "No expenses to show")
            return

        metrics = painter.fontMetrics()
        label_w = min(
            170.0, max(metrics.horizontalAdvance(label) for label, _ in self._items) + 10.0
        )
        value_w = max(metrics.horizontalAdvance(format_money(v)) for _, v in self._items) + 10.0
        bar_space = max(10.0, area.width() - label_w - value_w)
        lengths = bar_lengths([v for _, v in self._items], bar_space)
        row_h = min(float(self.ROW_HEIGHT), area.height() / len(self._items))

        for i, ((label, value), length) in enumerate(zip(self._items, lengths, strict=True)):
            top = area.top() + i * row_h
            row = QRectF(area.left(), top, label_w - 6, row_h)
            painter.setPen(text_color)
            painter.drawText(
                row,
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                metrics.elidedText(label, Qt.TextElideMode.ElideRight, int(row.width())),
            )
            bar = QRectF(area.left() + label_w, top + row_h * 0.15, length, row_h * 0.7)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(PALETTE[i % len(PALETTE)]))
            painter.drawRect(bar)
            painter.setPen(text_color)
            painter.drawText(
                QRectF(bar.right() + 6, top, value_w, row_h),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                format_money(value),
            )


class MonthlyBarChart(QWidget):
    """Grouped vertical bars: income vs. expenses for each month."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows: list[tuple[str, Decimal, Decimal]] = []
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(170)

    def set_months(self, rows: Sequence[tuple[str, Decimal, Decimal]]) -> None:
        """Rows are (month label, income, expenses)."""
        self._rows = list(rows)
        self.update()

    def rows(self) -> list[tuple[str, Decimal, Decimal]]:
        return list(self._rows)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        text_color = self.palette().text().color()
        painter.setPen(text_color)
        area = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if not self._rows:
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "No data to show")
            return

        metrics = painter.fontMetrics()
        legend_h = metrics.height() + 6
        axis_h = metrics.height() + 6
        top_label_h = metrics.height() + 2
        plot = QRectF(
            area.left(),
            area.top() + legend_h + top_label_h,
            area.width(),
            area.height() - legend_h - axis_h - top_label_h,
        )
        if plot.height() < 20:
            return

        # Legend
        x = area.left()
        for name, color in (("Income", INCOME_COLOR), ("Expenses", EXPENSE_COLOR)):
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRect(QRectF(x, area.top() + 3, 10, 10))
            painter.setPen(text_color)
            painter.drawText(
                QRectF(x + 14, area.top(), 90, legend_h), Qt.AlignmentFlag.AlignVCenter, name
            )
            x += 14 + metrics.horizontalAdvance(name) + 18

        top = nice_ceiling(max(max(i, e) for _, i, e in self._rows))
        group_w = plot.width() / len(self._rows)
        bar_w = min(48.0, group_w * 0.32)
        painter.setPen(text_color)
        painter.drawLine(plot.bottomLeft(), plot.bottomRight())
        for idx, (label, income, expenses) in enumerate(self._rows):
            center = plot.left() + group_w * (idx + 0.5)
            for offset, value, color in (
                (-bar_w, income, INCOME_COLOR),
                (0.0, expenses, EXPENSE_COLOR),
            ):
                height = float(value / top) * plot.height() if value > 0 else 0.0
                bar = QRectF(center + offset, plot.bottom() - height, bar_w - 2, height)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawRect(bar)
                painter.setPen(text_color)
                painter.drawText(
                    QRectF(bar.left() - 20, bar.top() - top_label_h, bar_w + 38, top_label_h),
                    Qt.AlignmentFlag.AlignCenter,
                    f"{value:,.0f}",
                )
            painter.setPen(text_color)
            painter.drawText(
                QRectF(center - group_w / 2, plot.bottom() + 2, group_w, axis_h),
                Qt.AlignmentFlag.AlignCenter,
                label,
            )
