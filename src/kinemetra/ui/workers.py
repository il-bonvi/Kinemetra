"""Lavori lunghi (conversione, taglio) in un thread, per non bloccare l'interfaccia."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    """Esegue `fn(report)`; `report(testo, frazione=None)` aggiorna messaggio e barra (0-1)."""

    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str, float)  # frazione < 0: durata non nota

    def __init__(self, fn: Callable[[Callable[..., None]], object], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn(lambda text, fraction=None: self.progress.emit(
                text, -1.0 if fraction is None else float(fraction)))
        except Exception as exc:  # mostrata all'utente, non deve uccidere il thread in silenzio
            self.failed.emit(str(exc))
        else:
            self.done.emit(result)
