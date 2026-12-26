"""Grafico del bilanciere: altezza e velocita' verticale nel tempo, sincronizzato col player."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal

from kinemetra.barbell.metrics import BarMetrics


class BarGraph(pg.GraphicsLayoutWidget):
    seek_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(230)
        self.setBackground(None)
        self._fps, self._n = 25.0, 0
        self._span = (0, 0)          # primo e ultimo frame misurato: il trascinamento resta li'
        self._scrubbing = False
        self.p_y = self.addPlot(row=0, col=0)
        self.p_v = self.addPlot(row=1, col=0)
        self.p_y.setLabel("left", "h (cm)")
        self.p_v.setLabel("left", "v (m/s)")
        self.p_v.setLabel("bottom", "tempo (s)")
        self.p_v.setXLink(self.p_y)
        for pl in (self.p_y, self.p_v):
            pl.showGrid(x=True, y=True, alpha=0.2)
            pl.setMenuEnabled(False)
            pl.hideButtons()                                # niente «A» (scala automatica)
            pl.setMouseEnabled(x=False, y=False)
            pl.getAxis("left").enableAutoSIPrefix(False)    # sempre cm e m/s, mai «x0.001»
        self._cursors = [pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1.5)) for _ in range(2)]
        self.p_y.addItem(self._cursors[0])
        self.p_v.addItem(self._cursors[1])
        for c in self._cursors:
            c.setZValue(10)                                 # sopra curve e righe tratteggiate
        self._items: list[tuple] = []

    def set_data(self, bm: BarMetrics, fps: float) -> None:
        for pl, it in self._items:
            pl.removeItem(it)
        self._items = []
        self._fps, self._n = fps, len(bm.t)
        pen = pg.mkPen("#ff50c8", width=2)
        for pl, v in ((self.p_y, bm.y_m * 100), (self.p_v, bm.vy)):
            it = pg.PlotDataItem(bm.t, v, pen=pen, connect="finite")
            pl.addItem(it)
            self._items.append((pl, it))
        zero = pg.InfiniteLine(angle=0, pen=pg.mkPen("#888", width=1))
        self.p_v.addItem(zero)
        self._items.append((self.p_v, zero))
        for i in (bm.i_low, bm.i_high):  # punto piu' basso e piu' alto della salita
            ln = pg.InfiniteLine(pos=bm.t[i], angle=90,
                                 pen=pg.mkPen("#ffe63c", width=1, style=pg.QtCore.Qt.PenStyle.DashLine))
            self.p_y.addItem(ln)
            self._items.append((self.p_y, ln))
        self.p_y.enableAutoRange()
        self.p_v.enableAutoRange()
        seen = bm.t[np.isfinite(bm.y_m)]          # solo il tratto misurato, non tutto il video
        self._span = (0, self._n - 1)
        if len(seen) > 1:
            self._span = (round(float(seen[0]) * fps), round(float(seen[-1]) * fps))
            self.p_y.setXRange(float(seen[0]), float(seen[-1]), padding=0.03)

    def wheelEvent(self, ev) -> None:
        ev.ignore()                               # la rotella scorre il pannello

    def set_position(self, frame: int) -> None:
        for c in self._cursors:
            c.setValue(frame / self._fps)

    # premere o trascinare sul grafico sposta il video, come sulla barra del tempo
    def mousePressEvent(self, ev) -> None:
        if ev.button() != Qt.MouseButton.LeftButton or self._n == 0:
            return
        pos = self.mapToScene(ev.position().toPoint())
        self._scrubbing = any(pl.vb.sceneBoundingRect().contains(pos) for pl in (self.p_y, self.p_v))
        if self._scrubbing:
            self._seek(pos)

    def mouseMoveEvent(self, ev) -> None:
        if self._scrubbing and ev.buttons() & Qt.MouseButton.LeftButton:
            self._seek(self.mapToScene(ev.position().toPoint()))
        else:
            super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev) -> None:
        self._scrubbing = False

    def _seek(self, pos) -> None:
        frame = round(self.p_y.vb.mapSceneToView(pos).x() * self._fps)
        self.seek_requested.emit(max(self._span[0], min(self._span[1], frame)))
