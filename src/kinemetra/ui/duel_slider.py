"""Barra di avanzamento del Confronto con i punti chiave del riferimento (sopra) e degli altri (sotto)."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSlider, QStyle, QStyleOptionSlider

from kinemetra.superpose import position_of


class KeySlider(QSlider):
    def __init__(self, parent=None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMinimumHeight(40)
        self.marks: list[tuple[float, str, str, int]] = []    # (posizione 0..1, nome, colore, lato)

    def set_marks(self, marks: list[tuple[float, str, str, int]]) -> None:
        self.marks = marks
        self.update()

    def x_of(self, pos: float) -> float:
        """Dove sta il centro del cursore alla posizione `pos`."""
        opt = QStyleOptionSlider()
        self.initStyleOption(opt)
        handle = self.style().pixelMetric(QStyle.PixelMetric.PM_SliderLength, opt, self)
        return handle / 2 + max(0.0, min(1.0, pos)) * (self.width() - handle)

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        p = QPainter(self)
        font = p.font()
        font.setPointSizeF(max(7.0, font.pointSizeF() * 0.85))
        p.setFont(font)
        right = [0.0, 0.0]
        mid = self.height() / 2
        for pos, name, color, side in sorted(self.marks):
            x = self.x_of(pos)
            p.fillRect(QRectF(x - 1.5, mid - 11 if side == 0 else mid + 3, 3, 8), QColor(color))
            w = p.fontMetrics().horizontalAdvance(name) + 2
            left = max(0.0, min(x + 4, self.width() - w))
            if left >= right[side]:                     # nomi che si toccano: resta solo il segno
                p.setPen(QColor(color))
                p.drawText(QRectF(left, 0 if side == 0 else mid + 6, w, mid - 6),
                           Qt.AlignmentFlag.AlignVCenter, name)
                right[side] = left + w + 4


def mark_keys(slider: KeySlider, sets: tuple | None, colors: list[str], mode: str, n: int) -> None:
    """I punti chiave di ogni alzata dove cadono con l'allineamento scelto.

    `sets`: (alzate coi punti chiave che allineano, alzate con tutti), il riferimento per primo,
    o None se non c'e' confronto.
    """
    marks = []
    if sets and n > 1:
        timing, full = sets
        for index, lift in enumerate(full):
            for frame, name in zip(lift.keys, lift.key_names):
                marks.append((position_of(timing, index, frame, mode), name, colors[index], min(index, 1)))
    slider.set_marks(marks)
