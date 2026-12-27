"""Tabella delle metriche del confronto."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem


class CompareTable(QTableWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(0, 4, parent)
        self.setHorizontalHeaderLabels(["Metrica", "A", "B", "B − A"])
        self.verticalHeader().hide()
        self.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.horizontalHeader().setStretchLastSection(True)

    def set_labels(self, a: str, b: str) -> None:
        self.setHorizontalHeaderLabels(["Metrica", a, b, "B − A"])

    def set_rows(self, rows: list[tuple[str, float | None, float | None]]) -> None:
        self.setRowCount(len(rows))
        for r, (name, a, b) in enumerate(rows):
            diff = None if a is None or b is None else b - a
            digits = 1 if "(°" in name else 2                # gradi (e °/s) con un decimale, secondi con due
            fmt = lambda v: "—" if v is None else f"{v:.{digits}f}"  # noqa: E731
            for c, text in enumerate([name, fmt(a), fmt(b), "—" if diff is None else f"{diff:+.{digits}f}"]):
                item = QTableWidgetItem(text)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(r, c, item)
        for c in range(self.columnCount()):       # una colonna che si allarga da sola resta tale
            if self.horizontalHeader().sectionResizeMode(c) != QHeaderView.ResizeMode.Stretch:
                self.resizeColumnToContents(c)
