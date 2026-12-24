"""Grandezza dello scheletro B nei sovrapposti: automatica («Auto», stessa taglia di A) o scelta a mano."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QSlider, QWidget

from kinemetra.compare import Lift
from kinemetra.superpose import size_ratio
from kinemetra.ui.kit import Chip


class _Slider(QSlider):
    """Scala in centesimi: uno scatto di rotella = 0,01 (con Ctrl 0,05)."""

    def wheelEvent(self, e) -> None:
        delta = e.angleDelta().y() or e.angleDelta().x()
        if delta:
            step = 5 if e.modifiers() & Qt.KeyboardModifier.ControlModifier else 1
            self.setValue(self.value() + (step if delta > 0 else -step))
        e.accept()


class DuelScale(QWidget):
    changed = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.chip = Chip("Auto")
        self.chip.setToolTip("Stessa taglia: scala di B da tibia + coscia + busto di A")
        self.chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.spin = QDoubleSpinBox()
        self.spin.setPrefix("× ")
        self.spin.setFixedWidth(96)
        self.spin.setRange(0.3, 3.0)
        self.spin.setSingleStep(0.01)
        self.spin.setDecimals(2)
        self.spin.setValue(1.0)
        self.spin.setKeyboardTracking(False)
        self.spin.setToolTip("Scala di B; 1,00 = com'è ripreso")
        self.one = Chip("Reset")
        self.one.setCheckable(False)
        self.one.setToolTip("Torna a 1,00: B com'è ripreso")
        self.one.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.one.clicked.connect(lambda _c=False: self.restore())
        self.slider = _Slider(Qt.Orientation.Horizontal)
        self.slider.setRange(50, 200)                   # oltre questi estremi si scrive nella casella
        self.slider.setValue(100)
        self.slider.setMinimumWidth(240)
        self.slider.setMaximumWidth(520)
        self.slider.setToolTip("Scala di B: trascina o usa la rotella (Ctrl: passi più grandi)")
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.spin.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addStretch(1)
        lay.addWidget(QLabel("Scala B"))
        lay.addWidget(self.slider, 3)
        lay.addWidget(self.spin)
        lay.addWidget(self.one)
        lay.addWidget(self.chip)
        lay.addStretch(1)
        self.slider.valueChanged.connect(lambda v: self.spin.setValue(v / 100))
        self.chip.toggled.connect(self._auto_toggled)
        self.spin.valueChanged.connect(self._by_hand)

    @property
    def value(self) -> float:
        return self.spin.value()

    def _set(self, value: float) -> None:
        self.spin.blockSignals(True)
        self.spin.setValue(value)
        self.spin.blockSignals(False)
        self._follow()

    def _follow(self) -> None:
        """Il cursore segue la casella, senza rimandare indietro il valore."""
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.spin.value() * 100))
        self.slider.blockSignals(False)

    def _by_hand(self, _value: float) -> None:
        self._follow()
        self.chip.blockSignals(True)
        self.chip.setChecked(False)
        self.chip.blockSignals(False)
        self.changed.emit()

    def _auto_toggled(self, on: bool) -> None:
        if not on:
            self._set(1.0)                      # spento: torna com'e' ripreso
        self.changed.emit()

    def restore(self) -> None:
        """Il pulsante «Reset»: scala 1,00 e automatica spenta."""
        self._set(1.0)
        self._by_hand(1.0)

    def reset(self) -> None:
        """Video nuovo: la scala scelta a mano non vale piu' (l'automatica si ricalcola)."""
        if not self.chip.isChecked():
            self._set(1.0)

    def update_for(self, a: Lift, b: Lift, say: Callable[[str], None]) -> None:
        if not self.chip.isChecked():
            return
        try:
            self._set(size_ratio(a, b))
        except ValueError as exc:
            say(str(exc))
            self._set(1.0)
