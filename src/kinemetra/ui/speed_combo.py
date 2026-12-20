"""Selettore delle velocità: una lista da cui scegliere; in fondo «Personalizzata…» per scrivere un valore (es. 0,35).

Non resta mai in modifica: scegliendo «Personalizzata…» compare un campo, che si chiude con Invio, con Esc o
cliccando altrove. I valori personalizzati restano poi nella lista."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QComboBox

from kinemetra.ui import speeds

CUSTOM = "Personalizzata…"


class SpeedCombo(QComboBox):
    value_changed = Signal(float)

    def __init__(self, value: float = 1.0, parent=None) -> None:
        super().__init__(parent)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setFixedWidth(100)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)       # così le scorciatoie da tastiera restano al video
        self.setToolTip(f"Velocità da {speeds.fmt(speeds.MIN)} a {speeds.fmt(speeds.MAX)}: scegli dalla lista "
                        f"o usa «{CUSTOM}» per scriverne una (es. 0,35).")
        self._values: list[float] = []
        self._value = 1.0
        self._fill(speeds.load(), value)
        self.activated.connect(self._chosen)

    def _fill(self, values: list[float], current: float) -> None:
        self._values = values
        self.blockSignals(True)
        self.clear()
        self.addItems([speeds.fmt(v) for v in values])
        self.addItem(CUSTOM)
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

    def _chosen(self, i: int) -> None:
        if i < len(self._values):
            self._set(self._values[i])
        else:
            self._begin_custom()

    # --- valore scritto a mano -----------------------------------------------------------
    def _begin_custom(self) -> None:
        self._select(self._value)
        self.setEditable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        edit = self.lineEdit()
        edit.clear()
        edit.setPlaceholderText("es. 0,35")
        edit.returnPressed.connect(self._typed)
        edit.installEventFilter(self)
        QApplication.instance().installEventFilter(self)  # i pulsanti senza focus non tolgono il focus: si guarda il clic
        edit.setFocus()

    def eventFilter(self, obj, ev) -> bool:
        if self.isEditable() and ev.type() == QEvent.Type.MouseButtonPress:
            w = QApplication.widgetAt(ev.globalPosition().toPoint())
            if w is None or not (w is self or self.isAncestorOf(w)):
                QTimer.singleShot(0, self._end_custom)
        if obj is self.lineEdit() and self.isEditable():
            if ev.type() == QEvent.Type.FocusOut or (ev.type() == QEvent.Type.KeyPress and ev.key() == Qt.Key.Key_Escape):
                QTimer.singleShot(0, self._end_custom)
        return super().eventFilter(obj, ev)

    def _typed(self) -> None:
        v = speeds.parse(self.lineEdit().text())
        if v is not None:
            changed = v != self._value
            if v not in self._values:
                self._fill(speeds.merged(self._values, v), v)
                speeds.save_custom(self._values)
            self._select(v)
            if changed:
                self.value_changed.emit(v)
        QTimer.singleShot(0, self._end_custom)            # invalido: torna al valore di prima

    def _end_custom(self) -> None:
        if not self.isEditable():
            return
        QApplication.instance().removeEventFilter(self)
        self.setEditable(False)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.clearFocus()
        self._select(self._value)

    # --- uso da fuori --------------------------------------------------------------------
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

    def wheelEvent(self, e) -> None:       # la rotella non cambia la velocità per sbaglio
        e.ignore()
