"""Lavori lunghi (conversione, taglio) in un thread, per non bloccare l'interfaccia."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QThread, Signal


class Cancelled(Exception):
    """Lanciata da `report` quando l'utente ha chiesto di fermare il lavoro."""


class Worker(QThread):
    """Esegue `fn(report)`; `report(testo, frazione=None)` aggiorna messaggio e barra (0-1)."""

    done = Signal(object)
    failed = Signal(str)
    cancelled = Signal()
    progress = Signal(str, float)  # frazione < 0: durata non nota

    def __init__(self, fn: Callable[[Callable[..., None]], object], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn
        self._stop = False

    def cancel(self) -> None:
        """Il lavoro si ferma al prossimo `report` (cioè subito dopo il blocco di frame in corso)."""
        self._stop = True

    def _report(self, text: str, fraction=None) -> None:
        if self._stop:
            raise Cancelled
        self.progress.emit(text, -1.0 if fraction is None else float(fraction))

    def run(self) -> None:
        try:
            result = self._fn(self._report)
        except Cancelled:
            self.cancelled.emit()
        except Exception as exc:  # mostrata all'utente, non deve uccidere il thread in silenzio
            self.failed.emit(str(exc))
        else:
            self.done.emit(result)
