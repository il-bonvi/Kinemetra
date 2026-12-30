"""Tracking e posa in un solo passaggio sul video; con una ripresa la posa si rifà solo dal frame del clic."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from kinemetra.ingest.frames import iter_frames
from kinemetra.ingest.probe import VideoInfo
from kinemetra.io.cache import CacheMeta, load_cache, save_cache
from kinemetra.pose.skeleton import N_POINTS
from kinemetra.tracking.static import static_track
from kinemetra.tracking.tracker import DETECTED, NOT_TRACKED, Track, merge_tracks, track_athlete
from kinemetra.workflow import get_detector, track_file

Progress = Callable[[int], None]


def _reusable(video: Path, n: int, model: str) -> tuple[np.ndarray, Track] | None:
    """Posa e tracking già salvati, se si possono riusare (stesso modello, stessa lunghezza)."""
    try:
        points, track, meta = load_cache(video)
    except (OSError, ValueError, KeyError):
        return None
    ok = meta.model == model and len(points) == n and len(track.boxes) == n
    return (points, track) if ok else None


def _pose_range(video: Path, track: Track, backend, points: np.ndarray, hi: int) -> None:
    """Stima la posa dei frame [0, hi) che hanno un riquadro ma nessun punto (cache vecchia o di altro modello)."""
    for i, frame in enumerate(iter_frames(video)):
        if i >= hi:
            break
        if track.status[i] != NOT_TRACKED:
            points[i] = backend.estimate(frame, track.boxes[i])


def run_track_and_pose(video: str | Path, info: VideoInfo, click: tuple[float, float], start: int, *,
                       mode: str = "balanced", view: str = "lateral", detector=None, backend=None,
                       progress: Progress | None = None, static: bool = False,
                       on_mode: Callable[[bool], None] | None = None) -> Path:
    """Segue l'atleta cliccato e ne stima la posa mentre decodifica: un solo passaggio sul video.

    Dopo una ripresa (tracking già presente) i frame prima di `start` tengono riquadri e punti salvati,
    se il modello è lo stesso; altrimenti la loro posa si rifà in coda, solo su quel tratto."""
    video = Path(video)
    n = info.n_frames
    if backend is None:
        from kinemetra.pose.rtmpose import RtmposeBackend

        backend = RtmposeBackend(mode)
    old_track = None
    tf = track_file(video)
    if tf.is_file():
        old_track = Track.from_dict(json.loads(tf.read_text(encoding="utf-8")))
    kept = _reusable(video, n, backend.name) if old_track is not None and start > 0 else None

    points = np.full((n, N_POINTS, 3), np.nan, np.float32)
    points[..., 2] = 0.0
    if kept is not None:
        points[:start] = kept[0][:start]

    def pose_here(i: int, box: np.ndarray, _status: int, frame: np.ndarray) -> None:
        if i < n:
            points[i] = backend.estimate(frame, box)

    detector = detector or get_detector()
    track = static_track(iter_frames(video), detector, click, start, n) if static else None
    if on_mode:
        on_mode(track is not None)
    if track is None:      # non è ferma (o non richiesto): rilevatore su ogni frame
        track = track_athlete(iter_frames(video), detector, click, start, n_frames=n,
                              progress=progress, on_frame=pose_here)
    else:
        for i, frame in enumerate(iter_frames(video)):
            if i < n and track.status[i] != NOT_TRACKED:
                pose_here(i, track.boxes[i], track.status[i], frame)
            if progress:
                progress(i)
    if old_track is not None:
        track = merge_tracks(old_track, track)
        if kept is None and start > 0:
            _pose_range(video, track, backend, points, start)
    tf.write_text(json.dumps(track.to_dict()), encoding="utf-8")
    meta = CacheMeta(fps=info.fps, fps_fraction=info.fps_fraction, n_frames=len(points), model=backend.name,
                     view=view, athlete={"start_frame": track.start})
    return save_cache(video, points, track, meta)
