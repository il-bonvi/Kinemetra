"""Miniature: primo frame del video, generato in un thread e messo in cache (`thumb.jpg`) nella cartella dell'alzata."""

from __future__ import annotations

import subprocess
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtGui import QImage

from kinemetra.ingest.ffmpeg import FFmpegError, find_executable

NAME = "thumb.jpg"
WIDTH = 320


def first_frame_jpeg(video: str | Path, width: int = WIDTH) -> bytes | None:
    """Il primo frame del video come JPEG (con la rotazione giusta); None se non si riesce a leggerlo."""
    try:
        exe = find_executable("ffmpeg")
        out = subprocess.run([exe, "-v", "error", "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-2",
                              "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1"], capture_output=True, timeout=30)
    except (FFmpegError, OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout or None


def is_fresh(video: Path, thumb: Path) -> bool:
    """La miniatura vale finché il video non è più recente di lei."""
    try:
        return thumb.stat().st_mtime >= video.stat().st_mtime
    except OSError:
        return False


class _Job(QRunnable):
    def __init__(self, owner: "Thumbs", key: str, video: Path, cache: Path | None) -> None:
        super().__init__()
        self.owner, self.key, self.video, self.cache = owner, key, video, cache

    def run(self) -> None:
        data = None
        if self.cache is not None and is_fresh(self.video, self.cache):
            try:
                data = self.cache.read_bytes()
            except OSError:
                data = None
        if data is None:
            data = first_frame_jpeg(self.video)
            if data and self.cache is not None:
                try:
                    self.cache.write_bytes(data)
                except OSError:
                    pass                                   # niente cache: la miniatura si vede comunque
        img = QImage.fromData(data) if data else QImage()
        try:
            self.owner.ready.emit(self.key, img)
        except RuntimeError:
            pass                                           # l'app si sta chiudendo: nessuno ascolta più


class Thumbs(QObject):
    """`request(key, video, cache)`: più richieste per la stessa chiave contano una volta; `ready(key, QImage)`
    (immagine nulla se il video non si legge)."""

    ready = Signal(str, QImage)

    def __init__(self) -> None:
        super().__init__()
        self._pool = QThreadPool()
        self._pool.setMaxThreadCount(2)
        self._pending: set[str] = set()
        self.ready.connect(lambda key, _img: self._pending.discard(key))

    def request(self, key: str, video: Path, cache: Path | None = None) -> None:
        if key in self._pending:
            return
        self._pending.add(key)
        self._pool.start(_Job(self, key, video, cache))

    def wait(self, ms: int = 5000) -> bool:
        return self._pool.waitForDone(ms)


_shared: Thumbs | None = None


def shared() -> Thumbs:
    global _shared
    if _shared is None:
        _shared = Thumbs()
    return _shared
