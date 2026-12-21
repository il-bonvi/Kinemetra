"""Grafico degli angoli nel tempo, sincronizzato con il player."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal

from kinemetra.ui.graph_legend import GraphLegend

PALETTE = ["#4ea8ff", "#ffa94d", "#6bd68a", "#ff6b81", "#c792ea", "#e6d35a", "#5fd4d4", "#b0b0b0"]


class AngleGraph(pg.PlotWidget):
    seek_requested = Signal(int)
    curves_changed = Signal(dict, object)       # colori e curve accese: per la lista in Aspetto

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(150)
        self.setBackground(None)
        self.setLabel("bottom", "tempo (s)")
        self.setLabel("left", "angolo 2D (°)")
        self.showGrid(x=True, y=True, alpha=0.2)
        self.setMenuEnabled(False)
        self.setMouseEnabled(x=False, y=False)
        self._cursor = pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1.5))
        self.addItem(self._cursor)
        self._fps = 25.0
        self._n = 0
        self._items: list = []
        self.scene().sigMouseClicked.connect(self._clicked)
        self.curve_legend = GraphLegend(self)
        self.curve_legend.hide()
        self.curve_toggled = self.curve_legend.toggled

    def colors(self, keys: list[str]) -> dict[str, str]:
        return {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(keys)}

    def set_data(self, values: dict[str, np.ndarray], unreliable: dict[str, np.ndarray],
                 fps: float, visible: set[str]) -> None:
        """Curva intera tratteggiata e tenue; tratto pieno solo dove i punti sono affidabili."""
        for it in self._items:
            self.removeItem(it)
        self._items = []
        self._fps = fps
        colors = self.colors(list(values))
        for k, v in values.items():
            if k not in visible:
                continue
            t = np.arange(len(v)) / fps
            self._n = len(v)
            faint = pg.PlotDataItem(t, v, pen=pg.mkPen(colors[k], width=1, style=Qt.PenStyle.DotLine),
                                    connect="finite")
            solid = pg.PlotDataItem(t, np.where(unreliable[k], np.nan, v),
                                    pen=pg.mkPen(colors[k], width=2), connect="finite")
            for it in (faint, solid):
                self.addItem(it)
                self._items.append(it)
        if not values:
            self._n = 0
        self.curve_legend.set_curves(colors, visible)
        self.curves_changed.emit(colors, set(visible))
        self.enableAutoRange()

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        if "curve_legend" in self.__dict__:
            self.curve_legend.place()

    def set_position(self, frame: int) -> None:
        self._cursor.setValue(frame / self._fps)

    def _clicked(self, ev) -> None:
        if self._n == 0:
            return
        x = self.getPlotItem().vb.mapSceneToView(ev.scenePos()).x()
        self.seek_requested.emit(max(0, min(self._n - 1, round(x * self._fps))))
