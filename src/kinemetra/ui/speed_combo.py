"""Casella delle velocita': scegli dalla lista o scrivi un valore (es. 0,35); i tuoi valori restano."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox

from kinemetra.ui import speeds


class SpeedCombo(QComboBox):
    value_changed = Signal(float)

    def __init__(self, value: float = 1.0, parent=None) -> None:
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setFixedWidth(84)
        self.setToolTip(f"Velocità: scegli o scrivi un valore da {speeds.fmt(speeds.MIN)} a "
                        f"{speeds.fmt(speeds.MAX)} (es. 0,35). I valori scritti restano nella lista.")
        self._values: list[float] = []
        self._value = 1.0
        self._fill(speeds.load(), value)
        self.activated.connect(lambda i: self._set(self._values[i]))
        self.lineEdit().editingFinished.connect(self._typed)

    def _fill(self, values: list[float], current: float) -> None:
        self._values = values
        self.blockSignals(True)
        self.clear()
        self.addItems([speeds.fmt(v) for v in values])
        self.blockSignals(False)
        self._select(current)

    def _select(self, v: float) -> None:
        self._value = v
        self.blockSignals(True)
        self.setCurrentIndex(self._values.index(v))
        self.blockSignals(False)

    def _set(self, v: float) -> None:
        if v != self._value:
            self._select(v)
            self.value_changed.emit(v)

    def _typed(self) -> None:
        v = speeds.parse(self.lineEdit().text())
        if v is None:                                   # non valido: torna al valore attuale
            self._select(self._value)
            self.lineEdit().clearFocus()
            return
        if v not in self._values:
            self._fill(speeds.merged(self._values, v), v)
            speeds.save_custom(self._values)
        self._set(v)
        self._select(v)
        self.lineEdit().clearFocus()                    # cosi' tornano le scorciatoie da tastiera

    def value(self) -> float:
        return self._value

    def set_value(self, v: float) -> None:
        """Imposta un valore (aggiungendolo alla lista se manca), senza emettere il segnale."""
        if v not in self._values:
            self._fill(speeds.merged(self._values, v), v)
        self._select(v)

    def step(self, delta: int) -> None:
        i = max(0, min(len(self._values) - 1, self._values.index(self._value) + delta))
        self._set(self._values[i])

    def wheelEvent(self, e) -> None:       # la rotella non cambia la velocita' per sbaglio
        e.ignore()
