"""Liste e tabelle con un testo guida quando sono vuote (stato vuoto)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QListWidget, QTableWidget


class _Hint:
    hint = ""

    def _paint_hint(self, empty: bool) -> None:
        if not (empty and self.hint):
            return
        p = QPainter(self.viewport())
        p.setPen(self.palette().placeholderText().color())
        p.drawText(self.viewport().rect().adjusted(16, 16, -16, -16),
                   Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.hint)


class HintList(_Hint, QListWidget):
    def __init__(self, hint: str = "", parent=None) -> None:
        super().__init__(parent)
        self.hint = hint

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        self._paint_hint(self.count() == 0)


class HintTable(_Hint, QTableWidget):
    def __init__(self, rows: int, cols: int, hint: str = "", parent=None) -> None:
        super().__init__(rows, cols, parent)
        self.hint = hint

    def paintEvent(self, ev) -> None:
        super().paintEvent(ev)
        self._paint_hint(self.rowCount() == 0)
