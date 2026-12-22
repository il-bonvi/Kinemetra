"""Angoli del Confronto: quali guardare, un grafico per angolo (A e B) e i goniometri sul video."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QSettings, Signal
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

import pyqtgraph as pg

from kinemetra.compare import Aligned, Lift
from kinemetra.ui.angle_overlay import AngleLabel
from kinemetra.ui.compare_plot import ComparePlot
from kinemetra.ui.graph import PALETTE
from kinemetra.ui.graph_legend import ChipRow

PER_ROW = 3


def _settings() -> QSettings:
    return QSettings("Kinemetra", "Kinemetra")


def angle_labels(lift: Lift, frame: int, keys: list[str], colors: dict[str, str]) -> list[AngleLabel]:
    """Goniometri e valori degli angoli `keys` di un'alzata al frame `frame`."""
    out = []
    for key in keys:
        if key not in lift.geom:
            continue
        kind, idx, extension = lift.geom[key]
        value, xy = lift.values[key][frame], lift.points[frame, list(idx), :2]
        if not np.isfinite(value) or not np.isfinite(xy).all():
            continue
        out.append(AngleLabel(kind, tuple(map(tuple, xy.tolist())), f"{value:.0f}°", colors[key],
                              bool(lift.unreliable[key][frame]), extension,
                              float(value) if lift.internal else None))
    return out


class DuelGraphs(QWidget):
    selection_changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        saved = str(_settings().value("duel/angles", "knee"))
        self._chosen = {k for k in saved.split(";") if k}       # ricordati tra una sessione e l'altra
        self._keys: list[str] = []
        self._data: tuple[Aligned, str, str] | None = None
        self.colors: dict[str, str] = {}
        self.plots: dict[str, ComparePlot] = {}
        self._cursors: list[pg.InfiniteLine] = []
        self._pos = 0.0
        self.chips = ChipRow()
        self.chips.toggled.connect(self._toggle)
        self._none = QLabel("Scegli qui sopra gli angoli da vedere.")
        self._none.setObjectName("Muted")
        self._grid = QGridLayout()
        self._grid.setSpacing(6)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.chips)
        lay.addWidget(self._none)
        lay.addLayout(self._grid, 1)
        lay.addStretch(0)

    def visible_keys(self) -> list[str]:
        return [k for k in self._keys if k in self._chosen]

    def set_data(self, aligned: Aligned | None, label_a: str = "", label_b: str = "") -> None:
        self._data = None if aligned is None else (aligned, label_a, label_b)
        keys = [] if aligned is None else aligned.keys
        if keys != self._keys:
            self._keys = list(keys)
            self.colors = {k: PALETTE[i % len(PALETTE)] for i, k in enumerate(keys)}
            self.chips.set_curves(self.colors, self._chosen & set(keys))
        self._draw()

    def set_position(self, pos: float) -> None:
        """Cursore alla posizione 0..1 dell'asse comune."""
        self._pos = pos
        if self._data is not None:
            for line in self._cursors:
                line.setValue(pos * self._data[0].x[-1])

    def _toggle(self, key: str, on: bool) -> None:
        self._chosen.add(key) if on else self._chosen.discard(key)
        _settings().setValue("duel/angles", ";".join(sorted(self._chosen)))
        self._draw()
        self.selection_changed.emit()

    def _draw(self) -> None:
        shown = self.visible_keys()
        if list(self.plots) != shown:                    # griglia nuova solo se cambia la scelta
            for plot in self.plots.values():
                self._grid.removeWidget(plot)
                plot.hide()
                plot.deleteLater()
            self.plots, self._cursors = {}, []
            for i, key in enumerate(shown):
                plot = ComparePlot()
                plot._legend.hide()                      # A e B hanno i colori delle intestazioni
                plot.setMinimumHeight(110)
                line = pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1.5))
                plot.addItem(line, ignoreBounds=True)
                self._grid.addWidget(plot, i // PER_ROW, i % PER_ROW)
                self.plots[key] = plot
                self._cursors.append(line)
        self._none.setVisible(bool(self._keys) and not shown)
        if self._data is None:
            return
        al, label_a, label_b = self._data
        for key, plot in self.plots.items():
            plot.set_curves(al.x, al.a[key], al.b[key], al.unreliable_a[key], al.unreliable_b[key],
                            label_a, label_b, al.xlabel, f"{key} (°)", al.bounds, False)
            plot.setLabel("left", f"{key} (°)", color=self.colors[key])     # stesso colore del goniometro
        self.set_position(self._pos)
