"""Orologio del confronto: una posizione sola (a passi) per le due alzate."""

from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QObject, Qt, QTimer, Signal


class Clock(QObject):
    moved = Signal(int)
    playing_changed = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.n, self.step, self.duration = 0, 0, 0.0
        self.speed, self.loop = 1.0, True
        self._from = 0
        self._elapsed = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(10)
        self._timer.timeout.connect(self._tick)

    @property
    def playing(self) -> bool:
        return self._timer.isActive()

    @property
    def pos(self) -> float:
        return self.step / (self.n - 1) if self.n > 1 else 0.0

    def setup(self, n: int, duration: float) -> None:
        """Nuova coppia: `n` posizioni che durano `duration` secondi a velocita' 1x."""
        pos = self.pos
        self.pause()
        self.n, self.duration = n, duration
        self.seek(round(pos * (n - 1)))

    def seek(self, step: int) -> None:
        self.step = max(0, min(step, self.n - 1))
        self.moved.emit(self.step)

    def jump(self, step: int) -> None:
        """Come `seek`, ma in riproduzione riparte da li'."""
        self.seek(step)
        if self.playing:
            self._restart()

    def move(self, delta: int) -> None:
        self.pause()
        self.seek(self.step + delta)

    def play(self) -> None:
        if self.playing or self.n < 2 or self.duration <= 0:
            return
        if self.step >= self.n - 1:
            self.seek(0)
        self._restart()
        self._timer.start()
        self.playing_changed.emit(True)

    def pause(self) -> None:
        if self.playing:
            self._timer.stop()
            self.playing_changed.emit(False)

    def toggle(self) -> None:
        self.pause() if self.playing else self.play()

    def set_speed(self, speed: float) -> None:
        self.speed = speed
        if self.playing:
            self._restart()

    def _restart(self) -> None:
        self._from = self.step
        self._elapsed.restart()

    def _tick(self) -> None:
        rate = (self.n - 1) / self.duration * self.speed       # passi al secondo
        target = self._from + int(self._elapsed.elapsed() / 1000 * rate)
        if target <= self.step:
            return
        if target < self.n - 1:
            self.seek(target)
        elif self.step < self.n - 1:
            self.seek(self.n - 1)                              # la posizione finale si vede sempre
        elif self.loop:
            self.seek(0)
            self._restart()
        else:
            self.pause()
