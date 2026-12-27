"""Gruppo «Scie» della scheda Aspetto: se mostrarle sul video e di quali articolazioni."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QWidget

from kinemetra.ui.overlay_style import TRAIL_JOINTS, TRAIL_MODES, OverlayStyle


class TrailBox(QWidget):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.mode = QComboBox()
        for text, key in TRAIL_MODES:
            self.mode.addItem(text, key)
        self.mode.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.mode.currentIndexChanged.connect(lambda _=0: self.changed.emit())
        self._last = "grow"                     # cosa riaccende il tasto W
        row = QHBoxLayout()
        self.joints: dict[str, QCheckBox] = {}
        for text, key in TRAIL_JOINTS:
            c = QCheckBox(text)
            c.setChecked(True)
            c.toggled.connect(lambda _=False: self.changed.emit())
            row.addWidget(c)
            self.joints[key] = c
        row.addStretch(1)
        form.addRow("Scie  [W]", self.mode)
        form.addRow(row)

    def toggle(self) -> None:
        if self.mode.currentData() == "off":
            self.mode.setCurrentIndex(self.mode.findData(self._last))
        else:
            self._last = self.mode.currentData()
            self.mode.setCurrentIndex(self.mode.findData("off"))

    def values(self) -> dict:
        return {"trail": self.mode.currentData(),
                "trail_joints": tuple(k for k, c in self.joints.items() if c.isChecked())}

    def load(self, st: OverlayStyle) -> None:
        for w, apply in ((self.mode, lambda: self.mode.setCurrentIndex(max(0, self.mode.findData(st.trail)))),
                         *((c, lambda c=c, k=k: c.setChecked(k in st.trail_joints)) for k, c in self.joints.items())):
            w.blockSignals(True)
            apply()
            w.blockSignals(False)
