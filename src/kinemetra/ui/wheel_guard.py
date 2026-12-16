"""La rotella non cambia i valori di caselle e menu a tendina se non li hai selezionati col clic:
altrimenti, scorrendo una scheda, si modificano le impostazioni per sbaglio."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QAbstractSpinBox, QApplication, QComboBox, QWidget

_GUARDED = (QAbstractSpinBox, QComboBox)


def _guarded(w: QObject | None) -> QWidget | None:
    """Casella o menu che contiene `w` (il campo di testo interno incluso)."""
    for _ in range(3):
        if w is None:
            return None
        if isinstance(w, _GUARDED):
            return w
        w = w.parent()
    return None


class WheelGuard(QObject):
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Wheel:
            target = _guarded(obj)
            focus = QApplication.focusWidget()
            if target is not None and focus is not target and not target.isAncestorOf(focus):
                event.ignore()          # passa all'area scorrevole sotto, senza toccare il valore
                return True
        return False


def install() -> WheelGuard:
    app = QApplication.instance()
    guard = getattr(app, "_wheel_guard", None)
    if guard is None:
        guard = WheelGuard(app)
        app.installEventFilter(guard)
        app._wheel_guard = guard
    return guard
