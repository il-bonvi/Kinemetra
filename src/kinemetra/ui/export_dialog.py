"""Opzioni del video annotato che non dipendono da cio' che si vede in app."""

from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
                               QVBoxLayout)

from kinemetra.export.annotated import ExportOptions
from kinemetra.ui.speed_combo import SpeedCombo

HEIGHTS = [("Originale", None), ("1080p", 1080), ("720p", 720)]


class ExportDialog(QDialog):
    def __init__(self, has_range: bool, speed: float = 1.0, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Esporta video annotato")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Vista, scheletro, angoli e traiettoria come li vedi in app\n"
                             "(scheda Aspetto per cambiarli)."))
        self.range_ = QCheckBox("Solo tra inizio (I) e fine (O)")
        self.range_.setEnabled(has_range)
        self.range_.setChecked(has_range)
        lay.addWidget(self.range_)
        form = QFormLayout()
        self.height = QComboBox()
        for name, _ in HEIGHTS:
            self.height.addItem(name)
        form.addRow("Altezza", self.height)
        self.slow = SpeedCombo(speed)       # stesse velocita' della riproduzione (parte da quella in uso)
        form.addRow("Velocità", self.slow)
        lay.addLayout(form)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def options(self, mark_in: int | None, mark_out: int | None) -> ExportOptions:
        rng = self.range_.isChecked() and self.range_.isEnabled()
        return ExportOptions(start=mark_in if rng else 0, end=mark_out if rng else None,
                             max_height=HEIGHTS[self.height.currentIndex()][1],
                             slow=self.slow.value())
