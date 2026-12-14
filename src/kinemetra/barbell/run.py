"""Rilevamento su tutti i frame di un video."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np

from kinemetra.barbell.base import Detection, ObjectBackend
from kinemetra.barbell.store import load_detections, save_detections
from kinemetra.ingest.frames import iter_frames


def detect_video(frames: Iterable[np.ndarray], backend: ObjectBackend,
                 progress: Callable[[int], None] | None = None) -> list[list[Detection]]:
    """Una lista di rilevamenti per frame (vuota dove non c'e' nulla)."""
    out: list[list[Detection]] = []
    for i, frame in enumerate(frames):
        out.append(list(backend.detect(frame)))
        if progress:
            progress(i)
    return out


def detect_file(video: str | Path, backend: ObjectBackend, force: bool = False,
                progress: Callable[[int], None] | None = None) -> list[list[Detection]]:
    """Rilevamenti di tutto il video, dalla cache se c'e' (stesso modello) e non `force`."""
    if not force:
        cached = load_detections(video, backend.name)
        if cached is not None:
            return cached
    per_frame = detect_video(iter_frames(video), backend, progress)
    save_detections(video, per_frame, backend.name)
    return per_frame
