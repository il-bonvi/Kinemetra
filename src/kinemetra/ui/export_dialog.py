"""Opzioni del video annotato."""

from __future__ import annotations

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
                               QFormLayout, QRadioButton, QVBoxLayout)

from kinemetra.export.annotated import ExportOptions
from kinemetra.ui.overlay_paint import SIDES

HEIGHTS = [("Originale", None), ("1080p", 1080), ("720p", 720)]
SLOWS = [("Normale (1x)", 1.0), ("Rallentato 0,5x", 0.5), ("Rallentato 0,25x", 0.25), ("Rallentato 0,1x", 0.1)]


class ExportDialog(QDialog):
    def __init__(self, has_bar: bool, has_range: bool, side: str | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Esporta video annotato")
        lay = QVBoxLayout(self)
        self.m_overlay = QRadioButton("Disegni sul video")
        self.m_black = QRadioButton("Solo scheletro su sfondo nero")
        self.m_side = QRadioButton("Affiancati: originale e scheletro")
        self.m_overlay.setChecked(True)
        grp = QButtonGroup(self)
        for r in (self.m_overlay, self.m_black, self.m_side):
            grp.addButton(r)
            lay.addWidget(r)
        self.skeleton = QCheckBox("Scheletro")
        self.angles = QCheckBox("Angoli")
        self.bar = QCheckBox("Traiettoria del bilanciere")
        for c in (self.skeleton, self.angles, self.bar):
            c.setChecked(True)
            lay.addWidget(c)
        self.bar.setEnabled(has_bar)
        self.bar.setChecked(has_bar)
        self.range_ = QCheckBox("Solo tra inizio (I) e fine (O)")
        self.range_.setEnabled(has_range)
        self.range_.setChecked(has_range)
        lay.addWidget(self.range_)
        form = QFormLayout()
        self.side = QComboBox()
        for name, value in SIDES:
            self.side.addItem(name, value)
        self.side.setCurrentIndex(max(0, self.side.findData(side)))
        form.addRow("Scheletro", self.side)
        self.height = QComboBox()
        for name, _ in HEIGHTS:
            self.height.addItem(name)
        form.addRow("Altezza", self.height)
        self.slow = QComboBox()
        for name, _ in SLOWS:
            self.slow.addItem(name)
        form.addRow("Velocità", self.slow)
        lay.addLayout(form)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)

    def options(self, mark_in: int | None, mark_out: int | None) -> ExportOptions:
        mode = "black" if self.m_black.isChecked() else "side" if self.m_side.isChecked() else "overlay"
        rng = self.range_.isChecked() and self.range_.isEnabled()
        return ExportOptions(mode=mode, start=mark_in if rng else 0, end=mark_out if rng else None,
                             max_height=HEIGHTS[self.height.currentIndex()][1], slow=SLOWS[self.slow.currentIndex()][1],
                             skeleton=self.skeleton.isChecked(), skeleton_side=self.side.currentData(), angles=self.angles.isChecked(),
                             bar=self.bar.isChecked() and self.bar.isEnabled())
