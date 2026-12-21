"""Lavori in background della finestra principale: avvio, avanzamento, fine, errori."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from kinemetra.ui.eta import Eta
from kinemetra.ui.workers import Worker


class JobMixin:
    """Per una finestra con `busy` (barra di avanzamento), `_worker` e barra di stato."""

    def _run(self, fn, on_done) -> None:
        w = Worker(fn, self)
        self._worker = w
        w.progress.connect(self._on_progress)
        w.done.connect(lambda r: (self._finish(), on_done(r)))
        w.failed.connect(lambda msg: (self._finish(), self._error(msg)))
        w.cancelled.connect(lambda: (self._finish(), self.statusBar().showMessage("Operazione annullata.")))
        self._eta = Eta()
        self.busy.setRange(0, 0)
        self.busy.show()
        self._show_stop(True)
        self._show_eta(None)
        w.start()

    def _on_progress(self, text: str, fraction: float) -> None:
        self.statusBar().showMessage(text)
        if fraction >= 0:
            self.busy.setRange(0, 100)
            self.busy.setValue(int(100 * min(1.0, fraction)))
        else:
            self.busy.setRange(0, 0)
        self._show_eta(self._eta.update(fraction) if getattr(self, "_eta", None) else None)

    def _show_eta(self, text: str | None) -> None:
        label = getattr(self, "eta_label", None)
        if label is not None:
            label.setText(text or "")
            label.setVisible(bool(text))

    def _finish(self) -> None:
        self.busy.hide()
        self._show_stop(False)
        self._show_eta(None)
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()

    def _error(self, msg: str) -> None:
        self.statusBar().showMessage("Operazione non riuscita.")
        QMessageBox.warning(self, "Kinemetra", msg)

    def _show_stop(self, on: bool) -> None:
        btn = getattr(self, "stop_btn", None)
        if btn is not None:
            btn.setVisible(on)
            btn.setEnabled(on)

    def ask_stop(self) -> None:
        """Il pulsante Interrompi: chiede conferma e interrompe il lavoro in corso."""
        w = self._worker
        if w is None:
            return
        ok = QMessageBox.question(self, "Interrompere l'operazione?",
                                  "L'operazione in corso verrà interrotta e il lavoro fatto finora andrà perso "
                                  "(i dati già salvati restano come prima).",
                                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                  QMessageBox.StandardButton.No)
        if ok == QMessageBox.StandardButton.Yes and self._worker is w:
            w.cancel()
            self.stop_btn.setEnabled(False)
            self.statusBar().showMessage("Interruzione in corso…")
