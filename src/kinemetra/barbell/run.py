"""Rilevamento su tutti i frame di un video."""

from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np

from kinemetra.barbell.base import Detection, ObjectBackend


def detect_video(frames: Iterable[np.ndarray], backend: ObjectBackend,
                 progress: Callable[[int], None] | None = None) -> list[list[Detection]]:
    """Una lista di rilevamenti per frame (vuota dove non c'e' nulla)."""
    out: list[list[Detection]] = []
    for i, frame in enumerate(frames):
        out.append(list(backend.detect(frame)))
        if progress:
            progress(i)
    return out
