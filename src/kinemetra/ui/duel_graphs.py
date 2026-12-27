"""Angoli del Confronto: quali guardare, un grafico per angolo (A e B), metriche e goniometri sul video."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

import pyqtgraph as pg

from kinemetra.compare import Aligned, Lift, difference
from kinemetra.ui.angle_overlay import AngleLabel
from kinemetra.ui.compare_plot import ComparePlot
from kinemetra.ui.duel_metrics import DuelMetrics
from kinemetra.ui.graph import PALETTE
from kinemetra.ui.graph_legend import ChipRow
from kinemetra.ui.kit import Button

PER_ROW = 3
BASE = 210              # altezza dei grafici: il resto va ai video
PLOT = 110              # altezza minima di una riga di grafici
QUANTITIES = (("Angolo (°)", "angle"), ("Velocità angolare (°/s)", "vel"),
              ("Velocità per 1 % di alzata", "norm"),
              ("Differenza B − A (°)", "diff"))


def curves(al: Aligned, key: str, quantity: str) -> tuple[np.ndarray, np.ndarray, str]:
    """Le curve di A e B per la grandezza scelta, con il titolo dell'asse."""
    if quantity == "angle":
        return al.a[key], al.b[key], f"{key} (°)"
    norm = quantity == "norm" and al.mode != "real"          # in tempo reale non c'e' percentuale
    a, b = (al.velocity(c, v, norm) for c, v in ((al.a[key], al.va[key]), (al.b[key], al.vb[key])))
    return a, b, f"{key} ({'°/%' if norm else '°/s'})"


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
    keys_requested = Signal()
    seek_requested = Signal(float)      # posizione 0..1 sull'asse comune
    height_changed = Signal()           # cambiata l'altezza che serve qui sotto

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
        self.quantity = QComboBox()
        for text, data in QUANTITIES:
            self.quantity.addItem(text, data)
        self.quantity.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.quantity.setCurrentIndex(max(0, self.quantity.findData(str(_settings().value("duel/quantity", "angle")))))
        self.quantity.currentIndexChanged.connect(self._quantity)
        top = QHBoxLayout()
        top.addWidget(self.chips, 1)
        self.find = Button("Trova punti chiave ▾", "secondary",
                           tip="Dal minimo o massimo di un angolo, in A e in B (salvati nei video)")
        self.find.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.find.clicked.connect(lambda _c=False: self.keys_requested.emit())
        top.addWidget(self.find, 0, Qt.AlignmentFlag.AlignTop)
        top.addWidget(self.quantity, 0, Qt.AlignmentFlag.AlignTop)
        self.metrics = DuelMetrics()
        shown = _settings().value("duel/metrics", False, type=bool)
        self.metrics.setVisible(shown)
        self.metrics.csv.setVisible(shown)
        top.addWidget(self.metrics.csv, 0, Qt.AlignmentFlag.AlignTop)
        self._wanted = 0
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addLayout(top)
        left.addWidget(self._none)
        left.addLayout(self._grid, 1)
        left.addStretch(0)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addLayout(left, 1)
        lay.addWidget(self.metrics)
        self._lifts: tuple[Lift, Lift] | None = None

    def visible_keys(self) -> list[str]:
        return [k for k in self._keys if k in self._chosen]

    def set_metrics_shown(self, on: bool) -> None:
        _settings().setValue("duel/metrics", on)
        self.metrics.setVisible(on)
        self.metrics.csv.setVisible(on)
        self._resize()

    def wanted_height(self) -> int:
        """Quanto serve per grafici e metriche senza scorrere."""
        rows = max(1, (len(self.visible_keys()) + PER_ROW - 1) // PER_ROW)
        plots = 34 + rows * (PLOT + 6)
        table = self.metrics.table_height() if not self.metrics.isHidden() else 0
        return max(BASE, plots, table)

    def _resize(self) -> None:
        wanted = self.wanted_height()
        if wanted != self._wanted:          # solo se cambia: il bordo trascinato a mano resta
            self._wanted = wanted
            self.height_changed.emit()

    def set_data(self, aligned: Aligned | None, label_a: str = "", label_b: str = "",
                 lifts: tuple[Lift, Lift] | None = None) -> None:
        self._lifts = lifts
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

    def _jump(self, x: float) -> None:
        if self._data is not None:
            end = float(self._data[0].x[-1])
            self.seek_requested.emit(min(max(x / end, 0.0), 1.0))

    def _toggle(self, key: str, on: bool) -> None:
        self._chosen.add(key) if on else self._chosen.discard(key)
        _settings().setValue("duel/angles", ";".join(sorted(self._chosen)))
        self._draw()
        self.selection_changed.emit()

    def _quantity(self, _index: int) -> None:
        _settings().setValue("duel/quantity", self.quantity.currentData())
        self._draw()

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
                plot.setMinimumHeight(PLOT)
                plot.jump.connect(self._jump)
                line = pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1.5))
                plot.addItem(line, ignoreBounds=True)
                self._grid.addWidget(plot, i // PER_ROW, i % PER_ROW)
                self.plots[key] = plot
                self._cursors.append(line)
        self._none.setVisible(bool(self._keys) and not shown)
        if self._lifts is not None:
            self.metrics.set_lifts(*self._lifts, shown)
        self._resize()
        if self._data is None:
            return
        al, label_a, label_b = self._data
        diff = self.quantity.currentData() == "diff"
        for key, plot in self.plots.items():
            plot.setToolTip("Sopra lo zero: angolo di B più grande di A.\n"
                            "Clic: vai a quel momento (vicino al punto: al massimo)." if diff else "")
            if diff:
                d, unreliable, peak = difference(al, key)
                plot.set_difference(al.x, d, unreliable, peak, self.colors[key], al.xlabel,
                                    f"{key} B − A (°)", al.bounds, al.mode == "keys")
                plot.setLabel("left", f"{key} B − A (°)", color=self.colors[key])
                continue
            a, b, ylabel = curves(al, key, self.quantity.currentData())
            plot.set_curves(al.x, a, b, al.unreliable_a[key], al.unreliable_b[key],
                            label_a, label_b, al.xlabel, ylabel, al.bounds, al.mode == "keys")
            plot.setLabel("left", ylabel, color=self.colors[key])     # stesso colore del goniometro
        self.set_position(self._pos)
