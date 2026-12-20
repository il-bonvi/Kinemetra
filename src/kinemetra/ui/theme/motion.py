"""Movimento: durate e curva uniche. Si anima solo la chrome, mai il frame del video."""

from __future__ import annotations

import os
import sys

from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation

DURATION = 150            # ms, nella forbice 120–180
CURVE = QEasingCurve.Type.OutCubic   # ease-out, senza rimbalzi


def reduced() -> bool:
    """True se l'utente ha chiesto meno movimento (Windows) o con KINEMETRA_NO_MOTION=1."""
    if os.environ.get("KINEMETRA_NO_MOTION") == "1":
        return True
    if sys.platform == "win32":
        try:
            import ctypes
            on = ctypes.c_int(1)
            ok = ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(on), 0)  # CLIENTAREAANIMATION
            return bool(ok) and not on.value
        except Exception:
            return False
    return False


def animate(target: QObject, prop: bytes, start, end, *, finished=None, duration: int = DURATION):
    """Anima `prop` da `start` a `end`. Con movimento ridotto imposta subito il valore.

    Ritorna l'animazione (da tenere in un attributo) oppure None se non è partita."""
    if reduced():
        target.setProperty(prop.decode(), end)
        if finished:
            finished()
        return None
    anim = QPropertyAnimation(target, prop, target)
    anim.setDuration(duration)
    anim.setEasingCurve(CURVE)
    anim.setStartValue(start)
    anim.setEndValue(end)
    if finished:
        anim.finished.connect(finished)
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)
    return anim
