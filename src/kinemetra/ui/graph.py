"""Grafico degli angoli nel tempo, sincronizzato con il player."""

from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal

from kinemetra.ui.cursor_plot import CursorCache
from kinemetra.ui.graph_legend import GraphLegend

PALETTE = ["#4ea8ff", "#ffa94d", "#6bd68a", "#ff6b81", "#c792ea", "#e6d35a", "#5fd4d4", "#b0b0b0"]
PAD_TOP, PAD_BOTTOM = 20, 6     # pixel liberi sopra (numeri delle rep) e sotto le curve


class SecondsAxis(pg.AxisItem):
    """L'unita' sta sui numeri: niente scritta sotto l'asse, che occupava una riga."""

    def tickStrings(self, values, scale, spacing):
        return [f"{t} s" for t in super().tickStrings(values, scale, spacing)]


class AngleGraph(CursorCache, pg.PlotWidget):
    seek_requested = Signal(int)
    curves_changed = Signal(dict, object)       # colori e curve accese: per la lista in Aspetto

    def __init__(self, parent=None) -> None:
        super().__init__(parent, axisItems={"bottom": SecondsAxis(orientation="bottom")})
        self._scrubbing = False
        self.setMinimumHeight(150)
        self.setBackground(None)
        self.setLabel("left", "angolo 2D (°)")
        self.showGrid(x=True, y=True, alpha=0.2)
        self.setMenuEnabled(False)
        self.hideButtons()                      # niente «A» (scala automatica)
        self.setMouseEnabled(x=False, y=False)
        self._fps = 25.0
        self._n = 0
        self._items: list = []
        self._reps: list[tuple[int, int]] = []
        self._rep_items: list = []
        self._turns: list[int] = []          # frame delle inversioni segnate
        self._turn_items: list = []
        self._yrange: tuple[float, float] | None = None
        self.curve_legend = GraphLegend(self)
        self.curve_legend.hide()
        self.curve_toggled = self.curve_legend.toggled
        self.getViewBox().sigResized.connect(lambda *_: self._fit())
        self.init_cursor(self.getViewBox())
        self.set_cursor(0.0)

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
        lows, highs = [], []
        for k, v in values.items():
            if k not in visible:
                continue
            t = np.arange(len(v)) / fps
            self._n = len(v)
            finite = v[np.isfinite(v)]
            if finite.size:
                lows.append(float(finite.min()))
                highs.append(float(finite.max()))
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
        self._yrange = (min(lows), max(highs)) if lows else None
        self._draw_reps()                       # gli fps possono essere cambiati
        self.enableAutoRange()
        self._make_header()
        self._fit()

    def _make_header(self) -> None:
        """Fascia sopra il grafico per i pulsanti degli angoli: cosi' non coprono le curve."""
        if self.plotItem is None:                       # widget in chiusura
            return
        legend = self.curve_legend
        top = legend.height() + 6 if legend._chips else 1
        self.getPlotItem().layout.setContentsMargins(1, top, 1, 1)

    def _fit(self) -> None:
        """Scala verticale aderente alle curve, con i margini fissi in pixel."""
        if self.plotItem is None:
            return
        vb = self.getViewBox()
        usable = vb.height() - PAD_TOP - PAD_BOTTOM
        if self._yrange is None or usable <= 10:
            return
        low, high = self._yrange
        unit = max(high - low, 1.0) / usable            # gradi per pixel
        vb.setYRange(low - PAD_BOTTOM * unit, high + PAD_TOP * unit, padding=0)
        for it in self._rep_items:
            if getattr(it, "label", None) is not None:
                it.label.setPosition(1 - 10 / vb.height())

    def set_reps(self, reps: list[tuple[int, int]]) -> None:
        """Inizio e fine di ogni rep (righe tratteggiate tenui) e il suo numero in mezzo."""
        self._reps = list(reps)
        self._draw_reps()

    def _draw_reps(self) -> None:
        for it in self._rep_items:
            self.removeItem(it)
        self._rep_items = []
        edge = pg.mkPen((150, 180, 220, 110), width=1, style=Qt.PenStyle.DashLine)
        for n, (s, e) in enumerate(self._reps, 1):
            items = [pg.InfiniteLine(s / self._fps, angle=90, pen=edge),
                     pg.InfiniteLine(e / self._fps, angle=90, pen=edge),
                     # riga invisibile a meta': porta solo il numero, che resta in alto con qualunque scala
                     pg.InfiniteLine((s + e) / 2 / self._fps, angle=90, pen=pg.mkPen(None), label=str(n),
                                     labelOpts={"position": 0.92, "color": (170, 190, 220, 190)})]
            for it in items:
                self.addItem(it, ignoreBounds=True)
                self._rep_items.append(it)
        self._fit()

    def set_turns(self, turns: list[tuple[int, str, str, float]]) -> None:
        """Punti di inversione (frame, scritta, colore, altezza della scritta): righe sottili."""
        for it in self._turn_items:
            self.removeItem(it)
        self._turns = [f for f, *_rest in turns]
        self._turn_items = []
        for frame, text, hue, height in turns:
            color = pg.mkColor(hue)
            color.setAlpha(120)
            line = pg.InfiniteLine(frame / self._fps, angle=90, label=text,
                                   labelOpts={"position": height, "color": hue},
                                   pen=pg.mkPen(color, width=1, style=Qt.PenStyle.DotLine))
            self._turn_items.append(line)
            self.addItem(line, ignoreBounds=True)

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        if "curve_legend" in self.__dict__:
            self.curve_legend.place()
            self._make_header()

    def set_position(self, frame: int) -> None:
        self.set_cursor(frame / self._fps)

    # clic e trascinamento sul grafico spostano il video (qui non si puo' modificare niente)
    def mousePressEvent(self, ev) -> None:
        scene = self.mapToScene(ev.position().toPoint())
        self._scrubbing = (ev.button() == Qt.MouseButton.LeftButton and self._n > 0
                           and self.getViewBox().sceneBoundingRect().contains(scene))
        if self._scrubbing:
            self._seek_at(scene)
            ev.accept()
        else:
            super().mousePressEvent(ev)

    def mouseMoveEvent(self, ev) -> None:
        if self._scrubbing and ev.buttons() & Qt.MouseButton.LeftButton:
            self._seek_at(self.mapToScene(ev.position().toPoint()))
            ev.accept()
        else:
            super().mouseMoveEvent(ev)

    def mouseReleaseEvent(self, ev) -> None:
        if self._scrubbing:
            self._scrubbing = False
            ev.accept()
        else:
            super().mouseReleaseEvent(ev)

    def _seek_at(self, scene) -> None:
        box = self.getViewBox()
        x = box.mapSceneToView(scene).x()
        frame = round(x * self._fps)
        reach = 6 * box.viewPixelSize()[0] * self._fps           # vicino a un'inversione: proprio lì
        near = min(self._turns, key=lambda f: abs(f - x * self._fps), default=None)
        if near is not None and abs(near - x * self._fps) <= reach:
            frame = near
        self.seek_requested.emit(max(0, min(self._n - 1, frame)))
