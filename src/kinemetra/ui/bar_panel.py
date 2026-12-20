"""Pannello Bilanciere: rilevamento, scelta dell'oggetto, scala e metriche."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QDoubleSpinBox, QLabel,
                               QPushButton, QRadioButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from kinemetra.barbell.metrics import BarMetrics
from kinemetra.ui.kit import FlowLayout, Section

ROWS = ["Escursione verticale", "Escursione orizzontale", "Percorso", "Durata della salita",
        "Velocità media in salita", "Velocità di picco in salita", "Velocità di picco in discesa"]


class BarPanel(QWidget):
    detect_requested = Signal()
    pick_requested = Signal()
    scale_pick_requested = Signal()
    scale_changed = Signal()
    csv_requested = Signal()
    clear_requested = Signal()
    overlay_toggled = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        row = FlowLayout(gap=6, equal=True)
        self._detect = self._btn("1. Rileva attrezzi  [Ctrl+B]", self.detect_requested.emit,
                                 "Cerca dischi e attrezzi in tutto il video (si salva accanto al video)")
        self._pick = self._btn("2. Scegli oggetto  [B]", self.pick_requested.emit,
                               "Mostra gli attrezzi del frame corrente: clicca su quello da seguire")
        row.addWidget(self._detect)
        row.addWidget(self._pick)
        lay.addLayout(row)
        row2 = FlowLayout(gap=6, equal=True)
        self.show_overlay = QCheckBox("Mostra traiettoria sul video")
        self.show_overlay.setChecked(True)
        self.show_overlay.toggled.connect(self.overlay_toggled.emit)
        self._clear = self._btn("Cancella traiettoria", self.clear_requested.emit,
                                "Toglie l'oggetto seguito e le metriche; i rilevamenti restano")
        row2.addWidget(self.show_overlay)
        row2.addWidget(self._clear)
        lay.addLayout(row2)
        self._status = QLabel("Apri un video.")
        self._status.setWordWrap(True)
        lay.addWidget(self._status)

        self.by_plate = QRadioButton("Scala dal diametro dell'oggetto")
        self.by_points = QRadioButton("Scala da due punti sul video")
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
        scale.form.addRow("", self._mark)
        lay.addWidget(scale)
        for w in (self.by_plate, self.by_points):
            w.toggled.connect(lambda _c: self.scale_changed.emit())
        self.scale_label = QLabel("")
        lay.addWidget(self.scale_label)

        self.table = QTableWidget(len(ROWS), 2)
        self.table.setHorizontalHeaderLabels(["Metrica", "Valore"])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setColumnWidth(0, 190)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setFixedHeight(self.table.horizontalHeader().height() + 30 * len(ROWS) + 6)
        self.table.verticalHeader().setDefaultSectionSize(30)
        for i, name in enumerate(ROWS):
            self.table.setItem(i, 0, QTableWidgetItem(name))
            self.table.setItem(i, 1, QTableWidgetItem(""))
        metrics = Section("Metriche")
        metrics.add(self.table)
        self._csv = self._btn("Esporta CSV  [Ctrl+Maiusc+B]", self.csv_requested.emit, "")
        metrics.add(self._csv)
        lay.addWidget(metrics)
        note = QLabel("Misure 2D nel piano dell'immagine: valide con camera ferma e perpendicolare "
                      "al piano dell'alzata. Salita = dal punto più basso al più alto che segue.")
        note.setWordWrap(True)
        lay.addWidget(note)
        lay.addStretch(1)
        self.set_enabled(False)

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
        for w in (self._detect, self._pick, self._mark, self._csv, self._clear):
            w.setEnabled(on)

    def set_status(self, text: str) -> None:
        self._status.setText(text)

    def set_picking(self, on: bool) -> None:
        self._pick.setText("Annulla  [Esc]" if on else "2. Scegli oggetto  [B]")

    def mode(self) -> str:
        return "points" if self.by_points.isChecked() else "plate"

    def set_scale_text(self, text: str) -> None:
        self.scale_label.setText(text)

    def set_metrics(self, bm: BarMetrics | None) -> None:
        vals = [""] * len(ROWS) if bm is None else [
            f"{bm.range_m * 100:.1f} cm", f"{bm.horizontal_m * 100:.1f} cm", f"{bm.path_m:.2f} m",
            f"{bm.up_time_s:.2f} s", f"{bm.up_mean_ms:.2f} m/s", f"{bm.up_peak_ms:.2f} m/s",
            f"{bm.down_peak_ms:.2f} m/s"]
        for i, v in enumerate(vals):
            self.table.item(i, 1).setText(v)
