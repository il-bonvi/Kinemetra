"""Riquadri dei video del Confronto: quante colonne servono per averli il piu' grandi possibile."""

from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QSize
from PySide6.QtWidgets import QWidget

GAP = 6
MIN_W = 270             # sotto questa larghezza l'intestazione non ci sta
HEAD = 40               # altezza tipica dell'intestazione di un riquadro
ROW_W = 390             # sovrapposti: larghezza di riferimento di un'intestazione


def best_columns(n: int, width: int, height: int, aspect: float) -> int:
    """Colonne che rendono i video piu' grandi (`aspect` = larghezza / altezza dei video)."""
    best, size = 1, -1.0
    for cols in range(1, n + 1):
        rows = math.ceil(n / cols)
        w = (width - GAP * (cols - 1)) / cols
        h = (height - GAP * (rows - 1)) / rows - HEAD
        if cols > 1 and w < MIN_W:
            break
        shown = min(w, h * aspect)                  # larghezza del video dentro il riquadro
        if shown >= size - 0.5:                     # a parita', piu' affiancati
            best, size = cols, max(size, shown)
    return best


class VideoGrid(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.tiles: list[QWidget] = []
        self.aspect = 9 / 16
        self.compact = False            # sovrapposti: solo le intestazioni

    def add(self, tile: QWidget) -> None:
        tile.setParent(self)
        self.tiles.append(tile)
        tile.show()
        self.arrange()

    def remove(self, tile: QWidget) -> None:
        self.tiles.remove(tile)
        tile.hide()
        tile.setParent(None)
        self.arrange()

    def set_compact(self, on: bool) -> None:
        self.compact = on
        if not on:
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
        self.updateGeometry()
        self.arrange()

    def columns(self) -> int:
        n = len(self.tiles)
        if self.compact:
            return max(1, min(n, self.width() // ROW_W))
        return best_columns(n, self.width(), self.height(), self.aspect) if n else 1

    def arrange(self) -> None:
        if not self.tiles:
            return
        cols = self.columns()
        rows = [self.tiles[i:i + cols] for i in range(0, len(self.tiles), cols)]
        w = (self.width() - GAP * (cols - 1)) // cols
        if self.compact:
            heights = [max(t.layout().totalHeightForWidth(w) if t.layout().hasHeightForWidth()
                           else t.layout().totalSizeHint().height() for t in row) for row in rows]
        else:
            heights = [(self.height() - GAP * (len(rows) - 1)) // len(rows)] * len(rows)
        y = 0
        for row, h in zip(rows, heights):
            for i, tile in enumerate(row):
                tile.setGeometry(i * (w + GAP), y, w, h)
            y += h + GAP
        if self.compact and self.maximumHeight() != y - GAP:
            self.setFixedHeight(y - GAP)

    def minimumSizeHint(self) -> QSize:
        return QSize(MIN_W * min(2, max(1, len(self.tiles))), 40 if self.compact else 200)

    def sizeHint(self) -> QSize:
        return QSize(1000, 40 if self.compact else 500)

    def resizeEvent(self, _e) -> None:
        self.arrange()

    def event(self, e) -> bool:
        if e.type() == QEvent.Type.LayoutRequest and self.compact:      # un'intestazione e' cambiata
            self.arrange()
        return super().event(e)
