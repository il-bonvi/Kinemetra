"""Campo di testo con etichetta flottante: sta nel campo a vuoto, sale sopra al focus o col testo."""

from __future__ import annotations

from PySide6.QtCore import Property, QEvent, QObject, QPoint, Qt, Signal
from PySide6.QtWidgets import QLabel, QLineEdit, QWidget

from kinemetra.ui.theme import motion

_H = 40          # altezza del campo
_Y_UP = 3        # etichetta salita
_Y_REST = 11     # etichetta a riposo (sulla riga del testo)


class Field(QWidget):
    textChanged = Signal(str)

    def __init__(self, label: str, text: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setFixedHeight(_H)
        self.edit = QLineEdit(text, self)
        self.edit.setObjectName("FieldEdit")
        self.label = QLabel(label, self)
        self.label.setObjectName("FieldLabel")
        self.label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._lift = 0.0
        self._anim = None
        self._place()
        self.edit.textChanged.connect(self.textChanged)
        self.edit.textChanged.connect(lambda _t: self._sync())
        self.edit.installEventFilter(self)
        self._sync(animated=False)

    def text(self) -> str:
        return self.edit.text()

    def setText(self, text: str) -> None:
        self.edit.setText(text)

    def eventFilter(self, obj: QObject, ev: QEvent) -> bool:
        if obj is self.edit and ev.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self._sync()
        return False

    def resizeEvent(self, ev) -> None:
        self.edit.setGeometry(0, 0, self.width(), _H)
        self._place()
        super().resizeEvent(ev)

    def _wanted(self) -> float:
        return 1.0 if (self.edit.hasFocus() or self.edit.text()) else 0.0

    def _sync(self, animated: bool = True) -> None:
        end = self._wanted()
        if end == self._lift and self._anim is None:
            return
        if animated and self.isVisible():
            self._anim = motion.animate(self, b"lift", self._lift, end, finished=self._done)
        else:
            self._lift = end
            self._place()

    def _done(self) -> None:
        self._anim = None

    def _place(self) -> None:
        y = round(_Y_REST + (_Y_UP - _Y_REST) * self._lift)
        self.label.adjustSize()
        self.label.move(QPoint(9, y))

    def _get_lift(self) -> float:
        return self._lift

    def _set_lift(self, v: float) -> None:
        self._lift = v
        self._place()

    lift = Property(float, _get_lift, _set_lift)
