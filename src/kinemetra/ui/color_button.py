"""Pulsante-campione per scegliere un colore."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QPushButton

from kinemetra.ui import theme


class ColorButton(QPushButton):
    changed = Signal(str)

    def __init__(self, color: str, tip: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(34, 22)
        self.setToolTip(tip)
        self._color = color
        self.clicked.connect(self._pick)
        self._paint()

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        self._color = color
        self._paint()

    def _paint(self) -> None:
        self.setStyleSheet(f"background-color: {self._color}; border: 1px solid {theme.tokens().testo_3};")

    def _pick(self) -> None:
        c = QColorDialog.getColor(QColor(self._color), self, "Scegli il colore")
        if c.isValid():
            self.set_color(c.name())
            self.changed.emit(c.name())
