"""Vista «Serie» del Confronto: le rep del video A sovrapposte, con media e dispersione, e la loro tabella."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QGridLayout, QHeaderView, QLabel, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from kinemetra.compare import Lift, lift_metrics
from kinemetra.series import Series, build_series
from kinemetra.superpose import rep_lift
from kinemetra.ui.graph import PALETTE
from kinemetra.ui.graph_legend import ChipRow

SHADES = ("#4ea8ff", "#6bd68a", "#e6d35a", "#ff6b81")      # dalla prima rep all'ultima
PER_ROW, ROW = 2, 22


def shade(i: int, n: int) -> QColor:
    pos = i / max(1, n - 1) * (len(SHADES) - 1)
    k = min(int(pos), len(SHADES) - 2)
    a, b, t = QColor(SHADES[k]), QColor(SHADES[k + 1]), pos - k
    return QColor(*(round(u + (v - u) * t) for u, v in zip(a.getRgb()[:3], b.getRgb()[:3])))


def rep_lifts(full: Lift, reps) -> list[Lift]:
    return [replace(rep_lift(full, reps[i], f"rep {i + 1}"), keys=[]) for i in range(len(reps))]


class SeriesView(QWidget):
    toggled = Signal(str, bool)          # angolo acceso/spento (la scelta e' quella del Confronto)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.data: Series | None = None
        self.lifts: list[Lift] = []
        self.picked: int | None = None                   # rep messa in risalto
        self.plots: dict[str, pg.PlotWidget] = {}
        self._chosen: set[str] = set()
        self.chips = ChipRow()
        self.chips.toggled.connect(self.toggled)
        self.note = QLabel("Ogni rep da inizio a fine (0–100 %). Bianco: media; fascia: ± 1 deviazione standard "
                           "(da 3 rep). Clic su una riga per metterla in risalto.")
        self.note.setObjectName("Muted")
        self.note.setWordWrap(True)
        self._grid = QGridLayout()
        self._grid.setSpacing(4)
        self.table = QTableWidget()
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.verticalHeader().setMinimumSectionSize(ROW)
        self.table.verticalHeader().setDefaultSectionSize(ROW)
        self.table.cellClicked.connect(lambda row, _c: self.pick(row))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.chips)
        lay.addWidget(self.note)
        lay.addLayout(self._grid, 1)
        lay.addWidget(self.table)

    def set_data(self, lifts: list[Lift], chosen: set[str]) -> None:
        """Solleva ValueError se le rep non bastano; la vista resta vuota."""
        same = [(a.start, a.end) for a in lifts] == [(a.start, a.end) for a in self.lifts]
        self.data, self.lifts, self._chosen = None, [], set(chosen)
        self.picked = self.picked if same else None
        try:
            self.data, self.lifts = build_series(lifts), lifts
        finally:
            self._draw()

    def pick(self, row: int) -> None:
        """Mette in risalto una rep; un secondo clic (o le righe di riepilogo) le rimette alla pari."""
        self.picked = None if row == self.picked or row >= len(self.lifts) else row
        self._draw()

    def _shown(self) -> list[str]:
        return [] if self.data is None else [k for k in self.data.keys if k in self._chosen]

    def _draw(self) -> None:
        keys = [] if self.data is None else self.data.keys
        colors = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(keys)}
        self.chips.set_curves(colors, self._chosen & set(keys))
        for plot in self.plots.values():
            self._grid.removeWidget(plot)
            plot.hide()
            plot.deleteLater()
        self.plots = {}
        for i, key in enumerate(self._shown()):
            plot = self._plot(key, colors[key])
            self._grid.addWidget(plot, i // PER_ROW, i % PER_ROW)
            self.plots[key] = plot
        self.note.setVisible(self.data is not None)
        self._fill_table()

    def _plot(self, key: str, color: str) -> pg.PlotWidget:
        s, plot = self.data, pg.PlotWidget()
        plot.setBackground(None)
        plot.setMinimumHeight(140)
        plot.setMenuEnabled(False)
        plot.setMouseEnabled(x=False, y=False)
        plot.hideButtons()
        plot.showGrid(x=True, y=True, alpha=0.2)
        plot.setLabel("left", f"{key} (°)", color=color)
        plot.setLabel("bottom", "alzata (%)")
        band = np.isfinite(s.sd[key])
        if band.any():
            low, high = (pg.PlotDataItem(s.x[band], (s.mean[key] + sign * s.sd[key])[band], pen=None)
                         for sign in (-1, 1))
            plot.addItem(pg.FillBetweenItem(low, high, brush=pg.mkBrush(255, 255, 255, 40)))
        n = len(self.lifts)
        order = sorted(range(n), key=lambda i: i == self.picked)       # quella in risalto sopra le altre
        for i in order:
            c = shade(i, n)
            c.setAlpha(255 if self.picked in (None, i) else 60)
            width = 3.0 if i == self.picked else 1.5
            y = s.curves[key][i]
            plot.plot(s.x, y, pen=pg.mkPen(c, width=1, style=Qt.PenStyle.DotLine), connect="finite")
            plot.plot(s.x, np.where(s.unreliable[key][i], np.nan, y), pen=pg.mkPen(c, width=width),
                      connect="finite")
        plot.plot(s.x, s.mean[key], pen=pg.mkPen("w", width=2.5), connect="finite")
        return plot

    def _fill_table(self) -> None:
        keys, n = self._shown(), len(self.lifts)
        head = ["Rep", "Durata (s)"] + [f"{k} {what}" for k in keys for what in ("min (°)", "max (°)")]
        rows = []
        for lift in self.lifts:
            m = lift_metrics(lift)
            rows.append([m["Durata (s)"]] + [m.get(f"{k} {what}") for k in keys for what in ("min (°)", "max (°)")])
        names = [str(i + 1) for i in range(n)]
        if rows:
            columns = list(zip(*rows))
            names += ["Media", "Ultima − prima"]
            rows += [[None if None in c else sum(c) / len(c) for c in columns],
                     [None if None in (c[0], c[-1]) else c[-1] - c[0] for c in columns]]
        t = self.table
        t.clear()
        t.setColumnCount(len(head))
        t.setRowCount(len(rows))
        t.setHorizontalHeaderLabels(head)
        t.verticalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for r, (name, values) in enumerate(zip(names, rows)):
            cells = [name]
            for c, v in enumerate(values):
                sign = "+" if name == "Ultima − prima" else ""
                digits = 2 if c == 0 else 1
                cells.append("—" if v is None else f"{round(v, digits) + 0.0:{sign}.{digits}f}")  # niente "-0.0"
            for c, text in enumerate(cells):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c == 0 and r < n:
                    item.setText(f"● {text}")
                    item.setForeground(shade(r, n))
                if r == self.picked:
                    item.setBackground(QColor(255, 255, 255, 30))
                t.setItem(r, c, item)
        t.setVisible(bool(rows))
        t.setFixedHeight(min(10, len(rows)) * ROW + t.horizontalHeader().sizeHint().height() + 2 * t.frameWidth())


def show_series(room, on: bool) -> None:
    """Accende o spegne la vista: resta l'intestazione di A (per cambiare video), il resto si nasconde."""
    a, b = room.slots
    loaded = a.full is not None
    for w in (b, room.transport, room.slider, room.time, room.loop_chip):
        w.setVisible(not on)
    for chip in room.series_hides:
        chip.setVisible(not on)
    room.series.setVisible(on and loaded)
    if on:
        a.rep_row.hide()
        a.pages.setVisible(not loaded)
        for w in (room.canvas, room.size, room.graphs):
            w.setVisible(False)
        room.slot_split.setMaximumHeight(a.minimumSizeHint().height() if loaded else 16777215)
        room._layout.setStretchFactor(room.slot_split, 0 if loaded else 3)
    elif loaded:
        a.rep_row.show()
