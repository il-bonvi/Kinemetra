"""Flusso di analisi senza interfaccia: persone, tracking, posa, angoli, riassunto, CSV.

Usato dalla finestra; la CLI ha i suoi comandi equivalenti. I rilevatori e i modelli di posa
si possono passare (`detector`, `backend`) per i test o per cambiare modello.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from kinemetra.angles import AngleResult, Preset, compute_angles
from kinemetra.corrections import load_corrections
from kinemetra.ingest.frames import iter_frames
from kinemetra.ingest.probe import VideoInfo
from kinemetra.io import CacheMeta, load_cache, save_cache
from kinemetra.io.cache import cache_paths
from kinemetra.pose import estimate_video
from kinemetra.processing import Processed, process
from kinemetra.tracking import select_at_click, track_athlete
from kinemetra.tracking.tracker import Track, merge_tracks

Progress = Callable[[int], None]
_detector = None


def get_detector():
    """Rilevatore di persone condiviso (il modello si carica una volta sola)."""
    global _detector
    from kinemetra.device import resolve

    if _detector is None or getattr(_detector, "device", resolve()) != resolve():
        from kinemetra.tracking.detector import DEFAULT_MODEL, RtmlibDetector

        _detector = RtmlibDetector(DEFAULT_MODEL)
    return _detector


def detect_people(frame: np.ndarray, detector=None) -> np.ndarray:
    """Riquadri (N, 4) delle persone in un frame, per scegliere l'atleta con un click."""
    return np.asarray((detector or get_detector()).detect(frame), dtype=float).reshape(-1, 4)


def pick_athlete(boxes: np.ndarray, click: tuple[float, float]) -> int:
    """Indice del riquadro scelto col click (ValueError se non c'e' nessuno vicino)."""
    return select_at_click(boxes, click)


def track_file(video: str | Path) -> Path:
    return Path(video).with_suffix(".track.json")


def has_analysis(video: str | Path) -> bool:
    npz, js = cache_paths(video)
    return track_file(video).is_file() and npz.is_file() and js.is_file()


def pose_is_stale(video: str | Path, mode: str) -> bool:
    """True se la cache c'è ed è stata fatta con un modello di posa diverso da `mode`."""
    from kinemetra.pose.rtmpose import backend_name

    js = cache_paths(video)[1]
    try:
        model = json.loads(js.read_text(encoding="utf-8")).get("model")
    except (OSError, ValueError):
        return False
    return model is not None and model != backend_name(mode)


def run_tracking(video: str | Path, click: tuple[float, float], start: int = 0, *,
                 n_frames: int | None = None, detector=None, progress: Progress | None = None) -> Track:
    """Segue l'atleta cliccato a `start` e salva `<video>.track.json`.

    Se esiste gia' un tracking dello stesso video, i frame prima di `start` restano
    quelli vecchi: cosi' un nuovo click riprende l'atleta dopo che e' uscito dal video.
    """
    track = track_athlete(iter_frames(video), detector or get_detector(), click, start,
                          n_frames=n_frames, progress=progress)
    tf = track_file(video)
    if tf.is_file():
        track = merge_tracks(Track.from_dict(json.loads(tf.read_text(encoding="utf-8"))), track)
    track_file(video).write_text(json.dumps(track.to_dict()), encoding="utf-8")
    return track


def run_pose(video: str | Path, info: VideoInfo, *, mode: str = "balanced", view: str = "lateral",
             backend=None, progress: Progress | None = None) -> Path:
    """Stima la posa sui frame tracciati e salva la cache (`.npz` + `.json`)."""
    tf = track_file(video)
    if not tf.is_file():
        raise ValueError("Tracking mancante: scegli prima l'atleta.")
    track = Track.from_dict(json.loads(tf.read_text(encoding="utf-8")))
    if backend is None:
        from kinemetra.pose.rtmpose import RtmposeBackend

        backend = RtmposeBackend(mode)
    points = estimate_video(iter_frames(video), track, backend, progress)
    meta = CacheMeta(fps=info.fps, fps_fraction=info.fps_fraction, n_frames=len(points),
                     model=backend.name, view=view, athlete={"start_frame": track.start})
    return save_cache(video, points, track, meta)


@dataclass
class Analysis:
    """Punti elaborati di un video, pronti per calcolare gli angoli di qualunque preset."""

    proc: Processed
    track: Track
    meta: CacheMeta

    @property
    def n_frames(self) -> int:
        return len(self.proc.points)


def load_analysis(video: str | Path, frame_size: tuple[int, int], *, cutoff_hz: float = 6.0,
                  filter_on: bool = True) -> Analysis:
    raw, track, meta = load_cache(video)
    corr = load_corrections(video)             # correzioni manuali sopra i punti del modello
    if corr is not None:
        raw = corr.apply(raw)
    proc = process(raw, meta.fps, cutoff_hz=cutoff_hz, filter_on=filter_on,
                   frame_size=frame_size, track=track)
    if corr is not None:
        corr.stamp(proc.points, proc.unreliable)     # i punti corretti restano dove li hai messi
    return Analysis(proc, track, meta)


def angles_for(a: Analysis, preset: Preset, *, side: str | None = None,
               facing: int | None = None, internal: bool = True) -> AngleResult:
    return compute_angles(a.proc, preset, side=side, facing=facing, internal=internal)


@dataclass(frozen=True)
class Extremes:
    minimum: float
    frame_min: int
    maximum: float
    frame_max: int
    reliable: bool  # False: calcolati anche su frame non affidabili (nessuno affidabile)


def summarize(res: AngleResult) -> dict[str, Extremes | None]:
    """Minimo e massimo di ogni angolo sui frame affidabili (None se non c'e' nessun valore)."""
    out: dict[str, Extremes | None] = {}
    for key, v in res.values.items():
        ok, reliable = np.isfinite(v) & ~res.unreliable[key], True
        if not ok.any():
            ok, reliable = np.isfinite(v), False
        if not ok.any():
            out[key] = None
            continue
        w = np.where(ok, v, np.nan)
        i0, i1 = int(np.nanargmin(w)), int(np.nanargmax(w))
        out[key] = Extremes(float(w[i0]), i0, float(w[i1]), i1, reliable)
    return out


def write_csv(path: str | Path, res: AngleResult, fps: float) -> Path:
    keys = list(res.values)
    n = len(next(iter(res.values.values()))) if keys else 0
    path = Path(path)
    with path.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["frame", "time_s"] + keys + [k + "_unreliable" for k in keys])
        for i in range(n):
            wr.writerow([i, f"{i / fps:.4f}"]
                        + ["" if np.isnan(res.values[k][i]) else f"{res.values[k][i]:.2f}" for k in keys]
                        + [int(res.unreliable[k][i]) for k in keys])
    return path
