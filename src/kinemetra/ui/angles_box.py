"""Controlli «Angoli» della scheda Aspetto: valori, fondo e arco («goniometro»)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QFormLayout, QWidget

from kinemetra.ui.overlay_style import OverlayStyle


class AnglesBox(QWidget):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.scale = self._spin(1.0, 0.5, 3.0, 0.1)
        self.box = self._check("Fondo scuro dietro i valori", True)
        self.box_opacity = self._spin(0.6, 0.0, 1.0, 0.1)
        self.follow = self._check("Nascondi gli angoli dei segmenti nascosti", True)
        self.arc = self._check("Mostra l'arco (goniometro)", True)
        self.under = self._check("Goniometro sotto lo scheletro", False)
        self.bones = self._check("Colora lo scheletro dentro il goniometro", False)
        self.arc_width = self._spin(2.0, 0.5, 8.0, 0.5)
        self.arc_radius = self._spin(1.0, 0.5, 3.0, 0.1)
        self.arc_fill = self._spin(0.0, 0.0, 1.0, 0.1)
        for label, w in (("Dimensione", self.scale), (None, self.box), ("Opacità del fondo", self.box_opacity),
                         (None, self.follow), (None, self.arc), (None, self.under), (None, self.bones), ("Spessore dell'arco", self.arc_width),
                         ("Raggio dell'arco", self.arc_radius), ("Riempimento dell'arco", self.arc_fill)):
            form.addRow(label, w) if label else form.addRow(w)

    def _check(self, text: str, on: bool) -> QCheckBox:
        c = QCheckBox(text)
        c.setChecked(on)
        c.toggled.connect(lambda _=False: self.changed.emit())
        return c

    def _spin(self, value: float, lo: float, hi: float, step: float) -> QDoubleSpinBox:
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setSingleStep(step)
        s.setDecimals(1)
        s.setValue(value)
        s.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        s.valueChanged.connect(lambda _v: self.changed.emit())
        return s

    def values(self) -> dict:
        return dict(angle_scale=self.scale.value(), angle_box=self.box.isChecked(),
                    box_opacity=self.box_opacity.value(), angles_follow_parts=self.follow.isChecked(),
                    arc_show=self.arc.isChecked(), arc_under=self.under.isChecked(),
                    arc_bones=self.bones.isChecked(), arc_width=self.arc_width.value(),
                    arc_radius=self.arc_radius.value(), arc_fill=self.arc_fill.value())

    def load(self, st: OverlayStyle) -> None:
        for w, v in ((self.scale, st.angle_scale), (self.box, st.angle_box), (self.box_opacity, st.box_opacity),
                     (self.follow, st.angles_follow_parts), (self.arc, st.arc_show),
                     (self.under, st.arc_under), (self.bones, st.arc_bones),
                     (self.arc_width, st.arc_width), (self.arc_radius, st.arc_radius),
                     (self.arc_fill, st.arc_fill)):
            w.blockSignals(True)
            w.setChecked(v) if isinstance(w, QCheckBox) else w.setValue(v)
            w.blockSignals(False)
