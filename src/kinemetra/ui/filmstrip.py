"""Miniature del video per la barra di taglio, lette in un thread a parte."""

from __future__ import annotations

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QImage

from kinemetra.ingest.frames import FrameReader

COUNT, HEIGHT = 24, 56


class Filmstrip(QThread):
    ready = Signal(int, object)  # posizione nella striscia, QImage

    def __init__(self, path, n_frames: int, parent=None) -> None:
        super().__init__(parent)
        self._path, self._n = path, n_frames

    def run(self) -> None:
        try:
            reader = FrameReader(self._path)
        except (ValueError, RuntimeError):
            return  # senza miniature la barra funziona lo stesso
        try:
            for k in range(COUNT):
                if self.isInterruptionRequested():
                    return
                frame = reader.read(int((k + 0.5) * self._n / COUNT))
                if frame is None:
                    continue
                h, w = frame.shape[:2]
                img = QImage(frame.data, w, h, frame.strides[0], QImage.Format.Format_BGR888)
                self.ready.emit(k, img.scaledToHeight(HEIGHT, Qt.TransformationMode.SmoothTransformation).copy())
        finally:
            reader.close()

    def stop(self) -> None:
        self.requestInterruption()
        self.wait()
