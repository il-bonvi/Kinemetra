"""Grafico di confronto: le due alzate sullo stesso asse."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QToolButton

from kinemetra.ui.cursor_plot import CursorCache

COLOR_A, COLOR_B = "#4ea8ff", "#ffa94d"
SNAP_PX = 12            # un clic cosi' vicino allo scostamento massimo va esattamente li'


class ComparePlot(CursorCache, pg.PlotWidget):
    jump = Signal(float)        # posizione sull'asse cliccata (solo nel grafico B − A)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setBackground(None)
        self.showGrid(x=True, y=True, alpha=0.2)
        self.setMenuEnabled(False)
        self._legend = self.addLegend(offset=(10, 10))
        self._items: list = []
        self._difference = False
        self.peak: float | None = None                # posizione dello scostamento massimo
        self.scene().sigMouseClicked.connect(self._clicked)
        self.init_cursor(self.getViewBox())
        self.getViewBox().setDefaultPadding(0.1)      # aria attorno alle curve e al pulsante
        self.recenter_btn = QToolButton(self)
        self.recenter_btn.setText("⤢")
        self.recenter_btn.setToolTip("Ricentra il grafico (dopo zoom o spostamento)")
        self.recenter_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.recenter_btn.setFixedSize(22, 22)
        self.recenter_btn.clicked.connect(lambda _c=False: self.recenter())

    def recenter(self) -> None:
        self.enableAutoRange()
        self.autoRange()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if "recenter_btn" in self.__dict__:
            self.recenter_btn.move(self.width() - 26, 4)      # in alto a destra, dentro il grafico
            self.recenter_btn.raise_()

    def clear_curves(self) -> None:
        for it in self._items:
            if isinstance(it, pg.TextItem):
                it.setParentItem(None)
                if it.scene() is not None:
                    it.scene().removeItem(it)
            else:
                self.removeItem(it)
        self._items = []
        self._difference, self.peak = False, None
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
            self._add_bounds(bounds)
        self.enableAutoRange()

    def set_difference(self, x: np.ndarray, diff: np.ndarray, unreliable: np.ndarray, peak: int | None,
                       color: str, xlabel: str, ylabel: str, bounds: list[float], show_bounds: bool) -> None:
        """Curva B − A con lo zero di riferimento e il punto di scostamento massimo."""
        self.clear_curves()
        self._difference = True
        self.setLabel("bottom", xlabel)
        self.setLabel("left", ylabel)
        zero = pg.PlotDataItem([x[0], x[-1]], [0.0, 0.0],           # lo zero resta sempre in vista
                               pen=pg.mkPen("#888888", width=1, style=Qt.PenStyle.DashLine))
        faint = pg.PlotDataItem(x, diff, pen=pg.mkPen(color, width=1, style=Qt.PenStyle.DotLine),
                                connect="finite")
        solid = pg.PlotDataItem(x, np.where(unreliable, np.nan, diff), pen=pg.mkPen(color, width=2.5),
                                connect="finite")
        for it in (zero, faint, solid):
            self.addItem(it)
            self._items.append(it)
        if show_bounds:
            self._add_bounds(bounds)
        if peak is not None:
            self.peak = float(x[peak])
            dot = pg.ScatterPlotItem([self.peak], [diff[peak]], size=9, pen=pg.mkPen("w"), brush=pg.mkBrush(color))
            self.addItem(dot)
            unit = " s" if xlabel.endswith("(s)") else " %"
            where = f"{self.peak:.2f}{unit}" if unit == " s" else f"{self.peak:.0f}{unit}"
            note = pg.TextItem(f"max {diff[peak]:+.1f}° a {where}", color="w")
            note.setParentItem(self.getViewBox())                   # fisso nell'angolo, non segue lo zoom
            note.setPos(4, 0)
            self._items += [dot, note]
        self.enableAutoRange()

    def _add_bounds(self, bounds: list[float]) -> None:
        for xb in bounds[1:-1]:  # punti chiave allineati
            line = pg.InfiniteLine(xb, angle=90, pen=pg.mkPen("#dc5adc", width=1, style=Qt.PenStyle.DashLine))
            self.addItem(line)
            self._items.append(line)

    def _clicked(self, event) -> None:
        box = self.getViewBox()
        if (not self._difference or event.button() != Qt.MouseButton.LeftButton
                or not box.sceneBoundingRect().contains(event.scenePos())):
            return
        self.click_at(box.mapSceneToView(event.scenePos()).x())

    def click_at(self, x: float) -> None:
        if self.peak is not None and abs(x - self.peak) <= SNAP_PX * self.getViewBox().viewPixelSize()[0]:
            x = self.peak
        self.jump.emit(float(x))

