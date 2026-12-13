"""Lavori lunghi (conversione, taglio) in un thread, per non bloccare l'interfaccia."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QThread, Signal


class Worker(QThread):
    """Esegue `fn(report)`; `report(testo)` aggiorna il messaggio di stato."""

    done = Signal(object)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, fn: Callable[[Callable[[str], None]], object], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            result = self._fn(self.progress.emit)
        except Exception as exc:  # mostrata all'utente, non deve uccidere il thread in silenzio
            self.failed.emit(str(exc))
        else:
            self.done.emit(result)
