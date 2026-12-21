"""Selettore colore a comparsa: campioni, recenti, esadecimale, spettro completo."""

from __future__ import annotations

import re

from PySide6.QtCore import QPoint, QSettings, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

_HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")
_HUES = (0, 25, 50, 95, 150, 185, 210, 240, 275, 320)
_LIGHT = (0.78, 0.62, 0.50, 0.36, 0.24)
_GREYS = ("#ffffff", "#e0e0e0", "#bdbdbd", "#9e9e9e", "#757575", "#4a4a4a", "#262626", "#000000")
_MAX_RECENT = 8


def parse_hex(text: str) -> str | None:
    m = _HEX.match(text.strip())
    return "#" + m.group(1).lower() if m else None


def swatches() -> list[list[str]]:
    rows = [list(_GREYS)]
    for light in _LIGHT:
        rows.append([QColor.fromHslF(h / 360, 0.85, light).name() for h in _HUES])
    return rows


def recents() -> list[str]:
    v = QSettings().value("colors/recent", [])
    if isinstance(v, str):
        v = [v]
    return [c for c in (v or []) if parse_hex(str(c))][:_MAX_RECENT]


def remember(color: str) -> None:
    lst = [c for c in recents() if c != color]
    QSettings().setValue("colors/recent", [color] + lst[:_MAX_RECENT - 1])


def _chip(color: str, size: int = 20) -> QPushButton:
    b = QPushButton()
    b.setFixedSize(size, size)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setToolTip(color)
    b.setStyleSheet(f"background:{color}; border:1px solid rgba(128,128,128,0.55); border-radius:4px;")
    return b


class ColorPicker(QFrame):
    """Popup: un clic su un campione sceglie e chiude."""

    picked = Signal(str)

    def __init__(self, current: str, parent=None) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("ColorPicker")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._current = current
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        grid = QGridLayout()
        grid.setSpacing(4)
        for r, row in enumerate(swatches()):
            for c, col in enumerate(row):
                grid.addWidget(self._swatch(col), r, c)
        lay.addLayout(grid)
        rec = recents()
        if rec:
            lay.addWidget(QLabel("Usati di recente"))
            row = QHBoxLayout()
            row.setSpacing(4)
            for col in rec:
                row.addWidget(self._swatch(col))
            row.addStretch(1)
            lay.addLayout(row)
        hexrow = QHBoxLayout()
        self.preview = _chip(current, 24)
        self.preview.setEnabled(False)
        self.hex = QLineEdit(current)
        self.hex.setMaxLength(7)
        self.hex.setPlaceholderText("#rrggbb")
        self.hex.returnPressed.connect(self._apply_hex)
        self.hex.textChanged.connect(self._preview)
        ok = QPushButton("Applica")
        ok.setAutoDefault(False)
        ok.clicked.connect(self._apply_hex)
        hexrow.addWidget(self.preview)
        hexrow.addWidget(self.hex, 1)
        hexrow.addWidget(ok)
        lay.addLayout(hexrow)
        full = QPushButton("Spettro completo…")
        full.setAutoDefault(False)
        full.clicked.connect(self._full)
        lay.addWidget(full)

    def _swatch(self, color: str) -> QPushButton:
        b = _chip(color)
        b.clicked.connect(lambda _=False, c=color: self._choose(c))
        return b

    def _preview(self, text: str) -> None:
        c = parse_hex(text)
        if c:
            self.preview.setStyleSheet(f"background:{c}; border:1px solid rgba(128,128,128,0.55); border-radius:4px;")

    def _apply_hex(self) -> None:
        c = parse_hex(self.hex.text())
        if c:
            self._choose(c)
        else:
            self.hex.selectAll()

    def _full(self) -> None:
        self.hide()
        c = QColorDialog.getColor(QColor(self._current), self.parentWidget(), "Spettro completo")
        if c.isValid():
            self._choose(c.name())

    def _choose(self, color: str) -> None:
        remember(color)
        self.picked.emit(color)
        self.close()

    def open_near(self, widget: QWidget) -> None:
        self.adjustSize()
        pos = widget.mapToGlobal(QPoint(0, widget.height() + 4))
        screen = widget.screen().availableGeometry()
        x = min(pos.x(), screen.right() - self.width())
        y = pos.y() if pos.y() + self.height() < screen.bottom() else widget.mapToGlobal(QPoint(0, -self.height() - 4)).y()
        self.move(max(screen.left(), x), max(screen.top(), y))
        self.show()
