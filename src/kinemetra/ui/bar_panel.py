"""Pannello Bilanciere: disco disegnato, scala e metriche."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDoubleSpinBox, QHeaderView, QPushButton,
                               QRadioButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QLabel, QWidget)

from kinemetra.barbell.metrics import BarMetrics
from kinemetra.ui.disc_section import DiscSection
from kinemetra.ui.kit import Section

ROWS = ["Escursione verticale", "Escursione orizzontale", "Percorso", "Durata della salita",
        "Velocità media in salita", "Velocità di picco in salita", "Velocità di picco in discesa"]


class BarPanel(QWidget):
    scale_pick_requested = Signal()
    scale_changed = Signal()
    csv_requested = Signal()
    overlay_toggled = Signal(bool)
    graph_place_toggled = Signal()
    dataset_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.discs = DiscSection()
        lay.addWidget(self.discs)

        self.graphs = Section("Grafici h e v")      # il grafico sta qui o sotto il video
        self.move_graph = self._btn("Sposta sotto il video", self.graph_place_toggled.emit, "")
        self.graphs.add(self.move_graph)
        self.graphs.hide()
        lay.addWidget(self.graphs)

        self.by_plate = QRadioButton("Diametro disco")
        self.by_points = QRadioButton("Due punti")
        self.by_plate.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.by_plate)
        grp.addButton(self.by_points)
        self.mm_plate = self._mm(450.0)
        self.mm_ref = self._mm(1000.0)
        self._mark = self._btn("Segna i due punti", self.scale_pick_requested.emit,
                               "Clicca due punti su una lunghezza nota (stesso piano del bilanciere)")
        scale = Section("Scala")
        scale.form.addRow(self.by_plate, self.mm_plate)
        scale.form.addRow(self.by_points, self.mm_ref)
        scale.add(self._mark)
        self.scale_label = QLabel("")
        self.scale_label.setWordWrap(True)
        scale.add(self.scale_label)
        lay.addWidget(scale)
        for w in (self.by_plate, self.by_points):
            w.toggled.connect(lambda _c: self._scale_mode())

        self.table = QTableWidget(len(ROWS), 2)
        self.table.horizontalHeader().hide()
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setFixedHeight(30 * len(ROWS) + 4)
        self.table.verticalHeader().setDefaultSectionSize(30)
        for i, name in enumerate(ROWS):
            self.table.setItem(i, 0, QTableWidgetItem(name))
            self.table.setItem(i, 1, QTableWidgetItem(""))
        self.table.setToolTip("Misure 2D nel piano dell'immagine: valide con camera ferma e perpendicolare "
                              "all'alzata. Salita = dal punto più basso al più alto che segue.")
        metrics = Section("Risultati")
        self.show_overlay = QCheckBox("Traiettoria mentre disegno")
        self.show_overlay.setChecked(True)
        self.show_overlay.toggled.connect(self.overlay_toggled.emit)
        metrics.add(self.show_overlay)
        hint = QLabel("Guardando il video: scheda Aspetto ▸ Bilanciere.")
        hint.setWordWrap(True)
        metrics.add(hint)
        metrics.add(self.table)
        self._csv = self._btn("Esporta CSV  [Ctrl+Maiusc+B]", self.csv_requested.emit, "Il CSV della rep in cui ti trovi")
        metrics.add(self._csv)
        lay.addWidget(metrics)
        lay.addWidget(self._btn("Esporta dataset dischi…", self.dataset_requested.emit,
                                "Immagini e annotazioni di tutti i video del catalogo, per addestrare il modello"))
        lay.addStretch(1)
        self._mark.hide()
        self.set_enabled(False)

    def _scale_mode(self) -> None:
        self._mark.setVisible(self.by_points.isChecked())
        self.scale_changed.emit()

    def _btn(self, text: str, slot, tip: str) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: slot())
        return b

    def _mm(self, value: float) -> QDoubleSpinBox:
        w = QDoubleSpinBox()
        w.setRange(10.0, 5000.0)
        w.setDecimals(0)
        w.setValue(value)
        w.setSuffix(" mm")
        w.valueChanged.connect(lambda _v: self.scale_changed.emit())
        return w

    # --- stato -------------------------------------------------------------------------
    def set_enabled(self, on: bool) -> None:
        for w in (self._mark, self._csv):
            w.setEnabled(on)

    def mode(self) -> str:
        return "points" if self.by_points.isChecked() else "plate"

    def set_scale_text(self, text: str) -> None:
        self.scale_label.setText(text)

    def set_metrics(self, bm: BarMetrics | None) -> None:
        vals = ["—"] * len(ROWS) if bm is None else [
            f"{bm.range_m * 100:.1f} cm", f"{bm.horizontal_m * 100:.1f} cm", f"{bm.path_m:.2f} m",
            f"{bm.up_time_s:.2f} s", f"{bm.up_mean_ms:.2f} m/s", f"{bm.up_peak_ms:.2f} m/s",
            f"{bm.down_peak_ms:.2f} m/s"]
        for i, v in enumerate(vals):
            self.table.item(i, 1).setText(v)
