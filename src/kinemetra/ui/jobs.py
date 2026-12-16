"""Lavori in background della finestra principale: avvio, avanzamento, fine, errori."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from kinemetra.ui.workers import Worker


class JobMixin:
    """Per una finestra con `busy` (barra di avanzamento), `_worker` e barra di stato."""

    def _run(self, fn, on_done) -> None:
        w = Worker(fn, self)
        self._worker = w
        w.progress.connect(self._on_progress)
        w.done.connect(lambda r: (self._finish(), on_done(r)))
        w.failed.connect(lambda msg: (self._finish(), self._error(msg)))
        self.busy.setRange(0, 0)
        self.busy.show()
        w.start()

    def _on_progress(self, text: str, fraction: float) -> None:
        self.statusBar().showMessage(text)
        if fraction >= 0:
            self.busy.setRange(0, 100)
            self.busy.setValue(int(100 * min(1.0, fraction)))
        else:
            self.busy.setRange(0, 0)

    def _finish(self) -> None:
        self.busy.hide()
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()

    def _error(self, msg: str) -> None:
        self.statusBar().showMessage("Operazione non riuscita.")
        QMessageBox.warning(self, "Kinemetra", msg)
