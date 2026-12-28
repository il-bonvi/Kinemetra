"""Carica in un thread i video scelti nel Confronto (uno alla volta) e tiene aperti i lettori dei frame."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from kinemetra import workflow as wf
from kinemetra.angles import load_preset
from kinemetra.compare import load_lift
from kinemetra.ingest import ingest
from kinemetra.ingest.frames import FrameReader
from kinemetra.reps import RepList, load_reps
from kinemetra.ui.workers import Worker


class DuelLoader(QObject):
    loaded = Signal(object, str, object, object, object, object)   # lato, scelta, alzata, video, rep, indice rep
    failed = Signal(object, str)

    def __init__(self, params: Callable[[], dict], parent=None) -> None:
        super().__init__(parent)
        self.params = params
        self._worker: Worker | None = None
        self._queue: list[tuple[object, str, int | None]] = []
        self._readers: dict[object, FrameReader] = {}
        self._dropped: set = set()

    @property
    def busy(self) -> bool:
        return self._worker is not None

    def load(self, slot, path: str, rep: int | None) -> None:
        if self._worker:
            self._queue.append((slot, path, rep))
            return
        p = self.params()

        def job(_report):
            res = ingest(path)
            if not wf.has_analysis(res.path):
                raise ValueError("Questo video non ha un'analisi: aprilo e premi Analizza.")
            lift = load_lift(res.path, (res.output.width, res.output.height), load_preset(p["preset"]),
                             label=slot.tag, side=p["side"], facing=None, internal=p["internal"],
                             cutoff_hz=p["cutoff"], filter_on=p["filter_on"])
            try:
                reps = load_reps(res.path, res.output.n_frames)
            except ValueError:
                reps = RepList()
            return lift, Path(res.path), reps

        def done(result):
            self._finish()
            if slot in self._dropped:                  # riquadro tolto mentre caricava
                self._next()
                return
            lift, working, reps = result
            self._close(slot)
            self._readers[slot] = FrameReader(working)
            self.loaded.emit(slot, path, lift, working, reps, rep)
            self._next()

        def failed(msg):
            self._finish()
            if slot not in self._dropped:
                self.failed.emit(slot, msg)
            self._next()

        self._worker = Worker(job, self)
        self._worker.done.connect(done)
        self._worker.failed.connect(failed)
        self._worker.start()

    def read(self, slot, index: int) -> np.ndarray | None:
        reader = self._readers.get(slot)
        return None if reader is None else reader.read(index)

    def drop(self, slot) -> None:
        """Riquadro tolto: via il suo lettore e i caricamenti in coda."""
        self._dropped.add(slot)
        self._queue = [q for q in self._queue if q[0] is not slot]
        self._close(slot)

    def wait(self) -> None:
        """Aspetta il lavoro in corso (chiusura e test)."""
        if self._worker:
            self._worker.wait()

    def close(self) -> None:
        self._queue.clear()
        self.wait()
        for slot in list(self._readers):
            self._close(slot)

    def _close(self, slot) -> None:
        reader = self._readers.pop(slot, None)
        if reader:
            reader.close()

    def _finish(self) -> None:
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()

    def _next(self) -> None:
        if self._queue:
            self.load(*self._queue.pop(0))
