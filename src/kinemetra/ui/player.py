"""Riproduzione e posizione nel video: legge i frame e avvisa con segnali."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QObject, QTimer, Qt, Signal

from kinemetra.ingest.frames import FrameReader
from kinemetra.ui.prefetch import Prefetch


class PlayerController(QObject):
    frame_changed = Signal(int, object)  # indice, frame BGR
    playing_changed = Signal(bool)
    jumped = Signal()                        # salto fatto durante la riproduzione, che continua

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._reader: FrameReader | None = None
        self._path = None
        self._pf: Prefetch | None = None
        self.n_frames = 0
        self.fps = 25.0
        self.index = 0
        self.speed = 1.0
        self.loop: tuple[int, int] | None = None  # (inizio, fine) inclusi
        self._clock = QElapsedTimer()
        self._f0 = 0
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(8)
        self._timer.timeout.connect(self._tick)

    @property
    def loaded(self) -> bool:
        return self._reader is not None

    @property
    def playing(self) -> bool:
        return self._timer.isActive()

    def load(self, path, fps: float, n_frames: int) -> None:
        self.close()
        self._reader, self._path = FrameReader(path), path
        self.fps, self.n_frames, self.index = fps, n_frames, 0
        self.seek(0)

    def close(self) -> None:
        self.pause()
        if self._reader:
            self._reader.close()
        self._reader = None
        self.n_frames = 0

    def seek(self, index: int) -> None:
        if not self._reader:
            return
        index = max(0, min(index, self.n_frames - 1))
        frame = self._reader.read(index)
        if frame is None:
            self.pause()
            return
        self.index = index
        self.frame_changed.emit(index, frame)

    def jump(self, index: int) -> None:
        """Va a `index` senza fermarsi: se stava riproducendo, continua da li'."""
        if not self.playing:
            self.seek(index)
            return
        self._stop_prefetch(wait=False)          # trascinando i salti sono tanti: non si aspetta il thread
        self.seek(index)
        if self.playing:                         # un frame illeggibile ferma
            self.jumped.emit()                   # chi gestisce il ciclo lo aggiorna prima di ripartire
            self._restart_clock()
            self._start_prefetch()

    def _end(self) -> int:
        """Ultimo frame da riprodurre: saltando oltre il ciclo si va avanti fino in fondo."""
        inside = self.loop and self.index <= self.loop[1]
        return self.loop[1] if inside else self.n_frames - 1

    def step(self, delta: int) -> None:
        self.pause()
        self.seek(self.index + delta)

    def play(self) -> None:
        if not self._reader or self.playing:
            return
        if self.loop:
            if not self.loop[0] <= self.index < self.loop[1]:
                self.seek(self.loop[0])
        elif self.index >= self.n_frames - 1:
            self.seek(0)
        self._restart_clock()
        self._start_prefetch()
        self._timer.start()
        self.playing_changed.emit(True)

    def pause(self) -> None:
        self._stop_prefetch()
        if self.playing:
            self._timer.stop()
            self.playing_changed.emit(False)

    def toggle(self) -> None:
        self.pause() if self.playing else self.play()

    def set_speed(self, speed: float) -> None:
        self.speed = speed
        if self.playing:
            self._restart_clock()

    def _start_prefetch(self) -> None:
        self._stop_prefetch()
        end = self._end()
        if self.index < end:
            self._pf = Prefetch(self._path, self.index + 1, end)

    def _stop_prefetch(self, wait: bool = True) -> None:
        if self._pf:
            self._pf.stop(wait)
            self._pf = None

    def _restart_clock(self) -> None:
        self._f0 = self.index
        self._clock.restart()

    def _tick(self) -> None:
        target = self._f0 + int(self._clock.elapsed() / 1000 * self.fps * self.speed)
        if target <= self.index:
            return
        end = self._end()
        if target > end:
            if self.loop:
                self.seek(self.loop[0])
                self._restart_clock()
                self._start_prefetch()
                return
            self.seek(end)
            self.pause()
            return
        got = self._pf.latest(target) if self._pf else None
        if got is not None and got[0] > self.index:
            self.index = got[0]
            self.frame_changed.emit(got[0], got[1])
