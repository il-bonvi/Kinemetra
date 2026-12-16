"""Stima della posa su tutti i frame, per l'atleta tracciato."""

from __future__ import annotations

from collections.abc import Callable, Iterable

import numpy as np

from kinemetra.pose.base import PoseBackend
from kinemetra.pose.skeleton import N_POINTS, empty_points
from kinemetra.tracking.tracker import NOT_TRACKED, Track


def estimate_video(frames: Iterable[np.ndarray], track: Track, backend: PoseBackend,
                   progress: Callable[[int], None] | None = None) -> np.ndarray:
    """Array (n_frame, N_POINTS, 3); NaN con confidenza 0 dove l'atleta non e' tracciato."""
    out = np.stack([empty_points() for _ in range(len(track.status))]) \
        if len(track.status) else np.empty((0, N_POINTS, 3), np.float32)
    tracked = np.flatnonzero(track.status != NOT_TRACKED)
    last = int(tracked[-1]) if len(tracked) else -1  # oltre non c'e' nulla da stimare
    for i, frame in enumerate(frames):
        if i > last:
            break
        if track.status[i] != NOT_TRACKED:
            out[i] = backend.estimate(frame, track.boxes[i])
        if progress:
            progress(i)
    return out
