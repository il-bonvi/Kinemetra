"""Grandezza degli scheletri nei sovrapposti: automatica («Auto», stessa taglia del riferimento) o a mano.

Ogni video diverso dal riferimento ha la sua scala; con piu' di due si sceglie quale regolare.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QSlider, QWidget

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
        self.chip.setToolTip("Stessa taglia del riferimento: scala da tibia + coscia + busto")
        self.chip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.spin = QDoubleSpinBox()
        self.spin.setPrefix("× ")
        self.spin.setFixedWidth(96)
        self.spin.setRange(0.3, 3.0)
        self.spin.setSingleStep(0.01)
        self.spin.setDecimals(2)
        self.spin.setValue(1.0)
        self.spin.setKeyboardTracking(False)
        self.spin.setToolTip("Scala; 1,00 = com'è ripreso")
        self.one = Chip("Reset")
        self.one.setCheckable(False)
        self.one.setToolTip("Torna a 1,00: com'è ripreso")
        self.one.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.one.clicked.connect(lambda _c=False: self.restore())
        self.slider = _Slider(Qt.Orientation.Horizontal)
        self.slider.setRange(50, 200)                   # oltre questi estremi si scrive nella casella
        self.slider.setValue(100)
        self.slider.setMinimumWidth(240)
        self.slider.setMaximumWidth(520)
        self.slider.setToolTip("Scala: trascina o usa la rotella (Ctrl: passi più grandi)")
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.spin.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addStretch(1)
        self._values: dict = {}                     # riquadro -> scala (assente = 1,00)
        self._key = None                            # quello che cursore e casella regolano
        self.label = QLabel("Scala")
        self.target = QComboBox()
        self.target.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.target.hide()
        self.target.currentIndexChanged.connect(self._target_changed)
        self._keys: list = []
        lay.addWidget(self.label)
        lay.addWidget(self.target)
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

    def of(self, key) -> float:
        return self._values.get(key, 1.0)

    def set_targets(self, targets: list[tuple[object, str]]) -> None:
        """`targets`: (riquadro, sigla) che si possono ridimensionare."""
        keys = [k for k, _ in targets]
        tags = [t for _, t in targets]
        if keys == self._keys and tags == [self.target.itemText(i) for i in range(self.target.count())]:
            return
        self._keys = keys
        self.target.blockSignals(True)
        self.target.clear()
        self.target.addItems(tags)
        if self._key not in keys:
            self._key = keys[0] if keys else None
        if self._key is not None:
            self.target.setCurrentIndex(keys.index(self._key))
        self.target.blockSignals(False)
        self.target.setVisible(len(keys) > 1)
        self.label.setText(f"Scala {tags[0]}" if len(tags) == 1 else "Scala")
        self._show()

    def _target_changed(self, index: int) -> None:
        if 0 <= index < len(self._keys):
            self._key = self._keys[index]
            self._show()

    def _show(self) -> None:
        """Casella e cursore sul valore del riquadro scelto, senza rimandarlo indietro."""
        self.spin.blockSignals(True)
        self.spin.setValue(self.of(self._key))
        self.spin.blockSignals(False)
        self._follow()

    def _follow(self) -> None:
        """Il cursore segue la casella, senza rimandare indietro il valore."""
        self.slider.blockSignals(True)
        self.slider.setValue(round(self.spin.value() * 100))
        self.slider.blockSignals(False)

    def _by_hand(self, value: float) -> None:
        if self._key is not None:
            self._values[self._key] = value
        self._follow()
        self.chip.blockSignals(True)
        self.chip.setChecked(False)
        self.chip.blockSignals(False)
        self.changed.emit()

    def _auto_toggled(self, on: bool) -> None:
        if not on:
            self._values.clear()                # spento: tornano com'e' ripresi
            self._show()
        self.changed.emit()

    def restore(self) -> None:
        """Il pulsante «Reset»: scala 1,00 e automatica spenta."""
        self.spin.blockSignals(True)
        self.spin.setValue(1.0)
        self.spin.blockSignals(False)
        self._by_hand(1.0)

    def reset(self, key=None) -> None:
        """Video nuovo (o altro riferimento, senza `key`): la scala a mano non vale piu'."""
        if not self.chip.isChecked():
            self._values.clear() if key is None else self._values.pop(key, None)
            self._show()

    def update_for(self, ref: Lift, others: dict, say: Callable[[str], None]) -> None:
        """`others`: riquadro -> alzata da portare alla taglia del riferimento."""
        if not self.chip.isChecked():
            return
        for key, lift in others.items():
            try:
                self._values[key] = min(max(size_ratio(ref, lift), self.spin.minimum()), self.spin.maximum())
            except ValueError as exc:
                say(str(exc))
                self._values[key] = 1.0
        self._show()
