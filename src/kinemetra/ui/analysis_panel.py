"""Pannello Analisi: scelta atleta, preset e opzioni, tabella degli angoli."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
                               QLabel, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from kinemetra.angles import list_presets
from kinemetra.device import set_preference
from kinemetra.ui.spark_delegate import COLOR, SERIES, SparkDelegate, reduce
from kinemetra.ui.kit import FlowLayout, HintTable, Section
from kinemetra.workflow import Extremes

SIDES = [("Come il preset", None), ("Vicino alla camera", "auto"), ("Sinistro", "left"),
         ("Destro", "right"), ("Entrambi", "both")]
FACINGS = [("Rilevato", None), ("Destra", 1), ("Sinistra", -1)]
MODELS = [("Leggero (s)", "lightweight"), ("Bilanciato (m)", "balanced"), ("Preciso (x, più lento)", "performance")]


class AnalysisPanel(QWidget):
    pick_requested = Signal()
    run_requested = Signal()
    csv_requested = Signal()
    repair_requested = Signal()
    undo_repair_requested = Signal()
    reset_requested = Signal()
    params_changed = Signal()
    visibility_changed = Signal()
    skeleton_toggled = Signal(bool)
    goto_requested = Signal(int)  # clic su min/max: frame dell'estremo

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        row = FlowLayout(gap=6, equal=True)
        self._pick = self._button("1. Scegli atleta  [A]", "Mostra le persone nel frame corrente: "
                                  "clicca sull'atleta", self.pick_requested.emit)
        self._run = self._button("2. Analizza  [Ctrl+R]", "Tracking, posa e angoli (la prima volta "
                                 "scarica i modelli)", self.run_requested.emit)
        row.addWidget(self._pick)
        row.addWidget(self._run)
        lay.addLayout(row)
        self._status = QLabel("Apri un video.")
        self._status.setWordWrap(True)
        lay.addWidget(self._status)

        form = QFormLayout()
        self.preset = QComboBox()
        self.preset.addItems(list_presets())
        if "squat" in list_presets():
            self.preset.setCurrentText("squat")
        self.side = self._combo(SIDES)
        self.facing = self._combo(FACINGS)
        self.clinical = QCheckBox("Angolo clinico (0° = estensione)")
        self.filter_on = QCheckBox("Filtro passa-basso")
        self.filter_on.setChecked(True)
        self.cutoff = QDoubleSpinBox()
        self.cutoff.setRange(1.0, 30.0)
        self.cutoff.setValue(6.0)
        self.cutoff.setSuffix(" Hz")
        self.device = QComboBox()
        for text, key in (("Automatico", "auto"), ("GPU", "gpu"), ("CPU", "cpu")):
            self.device.addItem(text, key)
        self.device.setToolTip("Automatico: usa la GPU NVIDIA se disponibile (serve "
                               "onnxruntime-gpu), altrimenti la CPU")
        self.model = QComboBox()
        for text, key in MODELS:
            self.model.addItem(text, key)
        self.model.setToolTip("Più grande = più preciso (soprattutto i piedi) ma più lento, specie su CPU. "
                              "Se cambi modello, «Analizza» rifà la posa e sostituisce quella salvata.")
        cfg = QSettings("Kinemetra", "Kinemetra")
        self.model.setCurrentIndex(max(0, self.model.findData(cfg.value("model", "balanced"))))
        self.model.currentIndexChanged.connect(
            lambda _=0: QSettings("Kinemetra", "Kinemetra").setValue("model", self.model.currentData()))
        self.device.setCurrentIndex(max(0, self.device.findData(cfg.value("device", "auto"))))
        set_preference(self.device.currentData())
        self.device.currentIndexChanged.connect(self._device_changed)
        self.skeleton = QCheckBox("Mostra scheletro sul video  [S]")
        self.skeleton.setChecked(True)
        form.addRow("Preset", self.preset)                    # le scelte che cambiano di più, in vista
        form.addRow("Modello posa", self.model)
        lay.addLayout(form)
        self.auto_repair = QCheckBox("Ripara la posa dopo l'analisi")
        self.auto_repair.setChecked(True)
        self.auto_repair.setToolTip("Rifà i frame in cui lo scheletro si accorcia o salta. "
                                    "Disattiva se i piedi si spostano molto (split, affondi)")
        self.static = QCheckBox("Atleta ferma sul posto (più veloce)")
        self.static.setChecked(True)
        self.static.setToolTip("Cerca l'atleta ogni 15 frame; se si sposta, torna da solo a ogni frame")
        adv = Section("Avanzate", opened=False)               # il resto, chiuso finché non serve
        adv.form.addRow("Lato", self.side)
        adv.form.addRow("Atleta rivolto a", self.facing)
        adv.form.addRow(self.clinical)
        adv.form.addRow("Calcolo modelli", self.device)
        adv.form.addRow(self.filter_on, self.cutoff)
        adv.form.addRow(self.auto_repair)
        adv.form.addRow(self.static)
        lay.addWidget(adv)
        self.show_angles = QCheckBox("Mostra angoli sul video  [D]")
        self.show_angles.setChecked(False)
        view = Section("Sul video")
        view.form.addRow(self.skeleton)
        view.form.addRow(self.show_angles)
        lay.addWidget(view)
        for w in (self.preset, self.side, self.facing):
            w.currentIndexChanged.connect(lambda _=0: self.params_changed.emit())
        for w in (self.clinical, self.filter_on):
            w.toggled.connect(lambda _=False: self.params_changed.emit())
        self.cutoff.editingFinished.connect(self.params_changed.emit)
        self.skeleton.toggled.connect(self.skeleton_toggled.emit)
        self.show_angles.toggled.connect(lambda _on: self.visibility_changed.emit())
        for w in (self.preset, self.side, self.facing, self.cutoff):
            w.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        self.table = HintTable(0, 5, "Nessuna analisi.\nScegli l'atleta e premi «Analizza».")
        self.table.setHorizontalHeaderLabels(["Angolo", "Ora", "Min", "Max", "Curva"])
        self.table.setItemDelegateForColumn(4, SparkDelegate(self.table))
        self.table.verticalHeader().hide()
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.table.setMinimumWidth(250)
        hh = self.table.horizontalHeader()
        hh.setStretchLastSection(False)
        for c, (mode, w) in enumerate(((hh.ResizeMode.Stretch, 0), (hh.ResizeMode.Fixed, 50), (hh.ResizeMode.Fixed, 56),
                                       (hh.ResizeMode.Fixed, 56), (hh.ResizeMode.Fixed, 62))):
            hh.setSectionResizeMode(c, mode)
            if w:
                self.table.setColumnWidth(c, w)
        self.hidden_curves: set[str] = set()       # curve spente: restano anche cambiando video o preset
        self.table.itemChanged.connect(self._item_changed)
        self.table.cellClicked.connect(self._cell_clicked)
        lay.addWidget(self.table, 1)
        lay.addWidget(self._button("Ripara posa", "Rifà i frame in cui lo scheletro si accorcia o salta "
                                   "(es. disco davanti al busto)", self.repair_requested.emit))
        lay.addWidget(self._button("Annulla riparazione", "Torna all'analisi di prima",
                                   self.undo_repair_requested.emit))
        self._csv = self._button("Esporta CSV  [Ctrl+Maiusc+E]", "Salva gli angoli accanto al video", self.csv_requested.emit)
        lay.addWidget(self._csv)
        lay.addSpacing(16)                                    # staccato dagli altri: è distruttivo
        lay.addWidget(self._button("Azzera analisi…", "Sposta nel Cestino tutte le analisi di questo video",
                                   self.reset_requested.emit))
        self.set_enabled(False)

    @staticmethod
    def _combo(options) -> QComboBox:
        c = QComboBox()
        for text, data in options:
            c.addItem(text, data)
        return c

    @staticmethod
    def _button(text: str, tip: str, fn) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda _=False: fn())
        return b

    def params(self) -> dict:
        return {"preset": self.preset.currentText(), "side": self.side.currentData(),
                "facing": self.facing.currentData(), "internal": not self.clinical.isChecked(),
                "cutoff": self.cutoff.value(), "filter_on": self.filter_on.isChecked()}

    def set_status(self, text: str) -> None:
        self._status.setText(text)

    def set_enabled(self, on: bool) -> None:
        for w in (self._pick, self._run):
            w.setEnabled(on)
        self._csv.setEnabled(False)

    def _device_changed(self) -> None:
        set_preference(self.device.currentData())
        QSettings("Kinemetra", "Kinemetra").setValue("device", self.device.currentData())

    def set_picking(self, on: bool) -> None:
        self._pick.setText("Clicca sull'atleta…  [Esc annulla]" if on else "1. Scegli atleta  [A]")

    def _cell_clicked(self, row: int, col: int) -> None:
        item = self.table.item(row, col)
        frame = item.data(Qt.ItemDataRole.UserRole) if item and col >= 2 else None
        if frame is not None:
            self.goto_requested.emit(int(frame))

    def _item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() != 0:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        (self.hidden_curves.discard if item.checkState() == Qt.CheckState.Checked else self.hidden_curves.add)(key)
        self.visibility_changed.emit()

    def set_hidden_curves(self, keys: set[str]) -> None:
        """Ripristina le curve spente (senza segnali: il ridisegno lo chiede chi chiama)."""
        self.hidden_curves = set(keys)
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            hidden = it.data(Qt.ItemDataRole.UserRole) in self.hidden_curves
            it.setCheckState(Qt.CheckState.Unchecked if hidden else Qt.CheckState.Checked)
        self.table.blockSignals(False)

    def set_curve_visible(self, key: str, on: bool) -> None:
        """Accende o spegne una curva (stessa spunta della tabella: il grafico si ridisegna da solo)."""
        for r in range(self.table.rowCount()):
            it = self.table.item(r, 0)
            if it.data(Qt.ItemDataRole.UserRole) == key:
                it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)

    def visible_keys(self) -> set[str]:
        return {self.table.item(r, 0).data(Qt.ItemDataRole.UserRole) for r in range(self.table.rowCount())
                if self.table.item(r, 0).checkState() == Qt.CheckState.Checked}

    def set_result(self, colors: dict[str, str], summary: dict[str, Extremes | None],
                   series: dict | None = None) -> None:
        self.table.blockSignals(True)
        self.table.setRowCount(len(colors))
        for r, (k, color) in enumerate(colors.items()):
            name = QTableWidgetItem(k)
            name.setData(Qt.ItemDataRole.UserRole, k)
            name.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            name.setCheckState(Qt.CheckState.Unchecked if k in self.hidden_curves else Qt.CheckState.Checked)
            name.setForeground(QColor(color))
            e = summary.get(k)
            cells = [name, QTableWidgetItem("—"),
                     QTableWidgetItem("—" if e is None else f"{e.minimum:.1f}°"),
                     QTableWidgetItem("—" if e is None else f"{e.maximum:.1f}°"),
                     QTableWidgetItem("")]
            if series is not None and k in series:
                cells[4].setData(SERIES, reduce(series[k]))
                cells[4].setData(COLOR, color)
            if e is not None:
                cells[2].setData(Qt.ItemDataRole.UserRole, e.frame_min)
                cells[3].setData(Qt.ItemDataRole.UserRole, e.frame_max)
                cells[2].setToolTip(f"Clic: vai al frame del minimo ({e.frame_min})")
                cells[3].setToolTip(f"Clic: vai al frame del massimo ({e.frame_max})")
            if e is not None and not e.reliable:
                for c in cells[2:]:
                    c.setForeground(QColor(150, 150, 150))
                    c.setToolTip("Nessun frame affidabile")
            for c, item in enumerate(cells):
                self.table.setItem(r, c, item)
        self.table.blockSignals(False)
        self._csv.setEnabled(bool(colors))

    def set_current(self, now: dict[str, tuple[float, bool]]) -> None:
        """Valori al frame corrente (a ogni frame): non devono far ridisegnare il grafico."""
        self.table.blockSignals(True)
        for r in range(self.table.rowCount()):
            k = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
            v, bad = now.get(k, (np.nan, True))
            item = self.table.item(r, 1)
            item.setText("—" if not np.isfinite(v) else f"{v:.1f}°")
            item.setForeground(QColor(150, 150, 150) if bad else self.palette().text().color())
        self.table.blockSignals(False)
