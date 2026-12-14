"""Grafico di confronto: le due alzate sullo stesso asse."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt

COLOR_A, COLOR_B = "#4ea8ff", "#ffa94d"


class ComparePlot(pg.PlotWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setBackground(None)
        self.showGrid(x=True, y=True, alpha=0.2)
        self.setMenuEnabled(False)
        self._legend = self.addLegend(offset=(10, 10))
        self._items: list = []

    def clear_curves(self) -> None:
        for it in self._items:
            self.removeItem(it)
        self._items = []
        self._legend.clear()

    def set_curves(self, x: np.ndarray, a: np.ndarray, b: np.ndarray, ua: np.ndarray, ub: np.ndarray,
                   label_a: str, label_b: str, xlabel: str, ylabel: str, bounds: list[float],
                   show_bounds: bool) -> None:
        """Curva piena dove i punti sono affidabili, tenue e punteggiata dove non lo sono."""
        self.clear_curves()
        self.setLabel("bottom", xlabel)
        self.setLabel("left", ylabel)
        for y, un, color, name in ((a, ua, COLOR_A, label_a), (b, ub, COLOR_B, label_b)):
            faint = pg.PlotDataItem(x, y, pen=pg.mkPen(color, width=1, style=Qt.PenStyle.DotLine),
                                    connect="finite")
            solid = pg.PlotDataItem(x, np.where(un, np.nan, y), pen=pg.mkPen(color, width=2.5),
                                    connect="finite", name=name)
            for it in (faint, solid):
                self.addItem(it)
                self._items.append(it)
        if show_bounds:
            for xb in bounds[1:-1]:  # punti chiave allineati
                line = pg.InfiniteLine(xb, angle=90, pen=pg.mkPen("#dc5adc", width=1, style=Qt.PenStyle.DashLine))
                self.addItem(line)
                self._items.append(line)
        self.enableAutoRange()
