"""Scheda Aspetto: cosa e come si disegna (scheletro, angoli). Vale in app e nel video esportato."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGridLayout,
                               QGroupBox, QLabel, QPushButton, QVBoxLayout, QWidget)

from kinemetra.ui.overlay_style import PALETTES, PARTS, SIDES, UNCERTAIN, OverlayStyle


class AppearancePanel(QWidget):
    changed = Signal()
    export_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)

        box = QGroupBox("Scheletro")
        form = QFormLayout(box)
        self.side = self._combo(SIDES)
        form.addRow("Lato", self.side)
        grid = QGridLayout()
        self.parts = {}
        for n, (key, name) in enumerate(PARTS):
            c = QCheckBox(name)
            c.setChecked(True)
            c.toggled.connect(lambda _=False: self.changed.emit())
            self.parts[key] = c
            grid.addWidget(c, n // 2, n % 2)
        form.addRow("Parti", grid)
        self.uncertain = self._combo(UNCERTAIN)
        self.distal = QCheckBox("Nascondi avambracci e piedi se incerti")
        self.distal.toggled.connect(lambda _=False: self.changed.emit())
        form.addRow("Punti incerti", self.uncertain)
        form.addRow(self.distal)
        self.palette = self._combo([(n, n) for n in PALETTES])
        form.addRow("Colori", self.palette)
        self.width = self._spin(2.0, 0.5, 10.0, 0.5)
        self.size = self._spin(3.5, 1.0, 12.0, 0.5)
        self.points = QCheckBox("Mostra i punti")
        self.points.setChecked(True)
        self.points.toggled.connect(lambda _=False: self.changed.emit())
        form.addRow("Spessore linee", self.width)
        form.addRow("Dimensione punti", self.size)
        form.addRow(self.points)
        lay.addWidget(box)

        box2 = QGroupBox("Angoli")
        form2 = QFormLayout(box2)
        self.angle_scale = self._spin(1.0, 0.5, 3.0, 0.1)
        self.angle_box = QCheckBox("Fondo scuro dietro i valori")
        self.angle_box.setChecked(True)
        self.angle_box.toggled.connect(lambda _=False: self.changed.emit())
        form2.addRow("Dimensione", self.angle_scale)
        form2.addRow(self.angle_box)
        lay.addWidget(box2)

        note = QLabel("Quello che vedi nel video, con queste impostazioni, è ciò che viene esportato "
                      "(vista, scheletro, angoli spuntati, traiettoria).")
        note.setWordWrap(True)
        lay.addWidget(note)
        self.export = QPushButton("Esporta video annotato…  [Ctrl+Maiusc+V]")
        self.export.clicked.connect(lambda _=False: self.export_requested.emit())
        lay.addWidget(self.export)
        lay.addStretch(1)
        for w in (self.side, self.uncertain, self.palette, self.width, self.size, self.angle_scale):
            w.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def _combo(self, options) -> QComboBox:
        c = QComboBox()
        for text, data in options:
            c.addItem(text, data)
        c.currentIndexChanged.connect(lambda _=0: self.changed.emit())
        return c

    def _spin(self, value: float, lo: float, hi: float, step: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(1)
        s.setValue(value)
        s.valueChanged.connect(lambda _v: self.changed.emit())
        return s

    def style(self) -> OverlayStyle:
        return OverlayStyle(
            side=self.side.currentData(),
            parts=frozenset(k for k, c in self.parts.items() if c.isChecked()),
            uncertain=self.uncertain.currentData(), hide_distal_uncertain=self.distal.isChecked(),
            palette=self.palette.currentData(), bone_width=self.width.value(),
            point_size=self.size.value(), show_points=self.points.isChecked(),
            angle_scale=self.angle_scale.value(), angle_box=self.angle_box.isChecked())
