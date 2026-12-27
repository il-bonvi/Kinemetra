"""Decodifica dei frame successivi in un thread, per non bloccare l'interfaccia in riproduzione."""

from __future__ import annotations

import queue
import threading
from pathlib import Path

import numpy as np

from kinemetra.ingest.frames import FrameReader


class Prefetch:
    """Legge in ordine i frame da `start` a `end` (inclusi) con un lettore proprio."""

    def __init__(self, path: str | Path, start: int, end: int, depth: int = 8) -> None:
        self._q: queue.Queue = queue.Queue(depth)
        self._stop = threading.Event()
        self._pending: tuple[int, np.ndarray] | None = None
        self._thread = threading.Thread(target=self._run, args=(str(path), start, end), daemon=True)
        self._thread.start()

    def _run(self, path: str, start: int, end: int) -> None:
        try:
            reader = FrameReader(path)
        except (ValueError, RuntimeError):
            return
        try:
            for i in range(start, end + 1):
                frame = reader.read(i)
                if frame is None:
                    return
                while not self._stop.is_set():
                    try:
                        self._q.put((i, frame), timeout=0.05)
                        break
                    except queue.Full:
                        continue
                if self._stop.is_set():
                    return
        finally:
            reader.close()

    def latest(self, target: int) -> tuple[int, np.ndarray] | None:
        """Il frame piu' recente con indice <= target (scarta i precedenti); None se non c'e'."""
        got = None
        while True:
            if self._pending is None:
                try:
                    self._pending = self._q.get_nowait()
                except queue.Empty:
                    break
            if self._pending[0] <= target:
                got, self._pending = self._pending, None
            else:
                break
        return got

    def stop(self, wait: bool = True) -> None:
        self._stop.set()
        if wait:
            self._thread.join(timeout=1.0)
