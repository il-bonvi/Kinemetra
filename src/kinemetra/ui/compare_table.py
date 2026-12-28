"""Tabella delle metriche del confronto: il primo video e' il riferimento.

Con due video: riferimento, altro e differenza. Con piu' video: una colonna per video e, tra
parentesi, la differenza dal riferimento.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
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
        """Due alzate: righe (nome, A, B); le intestazioni sono quelle di `set_labels`."""
        head = [self.horizontalHeaderItem(c).text() for c in (1, 2)]
        self.set_data(head, [], [(name, [a, b]) for name, a, b in rows])
        self.set_labels(*head)

    def set_data(self, tags: list[str], colors: list[str],
                 rows: list[tuple[str, list[float | None]]]) -> None:
        pair = len(tags) == 2
        head = ["Metrica", *tags] + ([f"{tags[1]} − {tags[0]}"] if pair else [])
        if self.columnCount() != len(head):
            stretch = self.horizontalHeader().sectionResizeMode(0)
            self.setColumnCount(len(head))
            self.horizontalHeader().setSectionResizeMode(0, stretch)
        self.setHorizontalHeaderLabels(head)
        for c, color in enumerate(colors if not pair else [], 1):
            self.horizontalHeaderItem(c).setForeground(QColor(color))
        self.setRowCount(len(rows))
        for r, (name, values) in enumerate(rows):
            digits = 1 if "(°" in name else 2                # gradi (e °/s) con un decimale, secondi con due
            ref = values[0]
            text = [name]
            for i, v in enumerate(values):
                cell = "—" if v is None else f"{v:.{digits}f}"
                if not pair and i and v is not None and ref is not None:
                    cell += f" ({v - ref:+.{digits}f})"
                text.append(cell)
            if pair:
                b = values[1]
                text.append("—" if ref is None or b is None else f"{b - ref:+.{digits}f}")
            for c, value in enumerate(text):
                item = QTableWidgetItem(value)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(r, c, item)
        for c in range(self.columnCount()):       # una colonna che si allarga da sola resta tale
            if self.horizontalHeader().sectionResizeMode(c) != QHeaderView.ResizeMode.Stretch:
                self.resizeColumnToContents(c)
