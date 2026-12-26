"""La rotella non cambia i valori di caselle e menu a tendina se non li hai selezionati col clic:
altrimenti, scorrendo una scheda, si modificano le impostazioni per sbaglio."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt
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
        # di suo Qt dà il focus alla casella appena arriva la rotella, prima di questo filtro:
        # si toglie quel modo di selezionarla, restano il clic e il tasto Tab
        if (event.type() == QEvent.Type.Polish and isinstance(obj, _GUARDED)
                and obj.focusPolicy() == Qt.FocusPolicy.WheelFocus):
            obj.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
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
