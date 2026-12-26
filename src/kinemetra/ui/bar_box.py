"""Gruppo «Bilanciere» della scheda Aspetto: cosa mostrare sul video e come è fatta la riga."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QWidget

from kinemetra.ui.color_button import ColorButton
from kinemetra.ui.overlay_style import BAR_LINES, BAR_PATHS, OverlayStyle


class BarBox(QWidget):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        base = OverlayStyle()
        form = QFormLayout(self)
        form.setContentsMargins(0, 0, 0, 0)
        self.path = self._combo(BAR_PATHS)
        self.disc = self._check("Mostra anche il disco", base.bar_disc)
        self.color = ColorButton(base.bar_color, "Colore della traiettoria e del disco")
        self.color.changed.connect(lambda _c: self.changed.emit())
        self.width = self._spin(base.bar_width, 0.5, 10.0, 0.5)
        self.line = self._combo(BAR_LINES)
        self.opacity = self._spin(base.bar_opacity, 0.2, 1.0, 0.1)
        self.dot = self._check("Pallino in punta (quando si disegna)", base.bar_dot)
        form.addRow("Traiettoria", self.path)
        form.addRow(self.disc)
        for label, w in (("Colore", self.color), ("Spessore", self.width), ("Linea", self.line),
                         ("Opacità", self.opacity)):
            form.addRow(label, w)
        form.addRow(self.dot)
        self.load(base)          # i menu partono dai valori di base, non dalla prima voce

    def values(self) -> dict:
        return dict(bar_path=self.path.currentData(), bar_disc=self.disc.isChecked(),
                    bar_color=self.color.color(), bar_width=self.width.value(),
                    bar_stroke=self.line.currentData(), bar_opacity=self.opacity.value(),
                    bar_dot=self.dot.isChecked())

    def load(self, st: OverlayStyle) -> None:
        """Imposta i controlli senza emettere un cambiamento per ognuno."""
        widgets = (self.path, self.disc, self.width, self.line, self.opacity, self.dot)
        for w in widgets:
            w.blockSignals(True)
        self.path.setCurrentIndex(max(0, self.path.findData(st.bar_path)))
        self.line.setCurrentIndex(max(0, self.line.findData(st.bar_stroke)))
        self.disc.setChecked(st.bar_disc)
        self.dot.setChecked(st.bar_dot)
        self.width.setValue(st.bar_width)
        self.opacity.setValue(st.bar_opacity)
        for w in widgets:
            w.blockSignals(False)
        self.color.set_color(st.bar_color)

    def _combo(self, options) -> QComboBox:
        c = QComboBox()
        for text, data in options:
            c.addItem(text, data)
        c.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        c.currentIndexChanged.connect(lambda _=0: self.changed.emit())
        return c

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
