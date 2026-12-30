"""Tracking dell'atleta scelto con un click: associazione per IoU con predizione di moto."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

import numpy as np

from kinemetra.tracking.boxes import center, iou, select_at_click, size
from kinemetra.tracking.detector import PersonDetector

NOT_TRACKED, DETECTED, PREDICTED = 0, 1, 2
MIN_HEIGHT = 0.65  # sotto questa frazione dell'ultimo riquadro buono è un pezzo di atleta


@dataclass
class Track:
    boxes: np.ndarray  # (n, 4) x1,y1,x2,y2; NaN dove l'atleta non e' tracciato
    status: np.ndarray  # (n,) 0 non tracciato, 1 rilevato, 2 stimato (rilevatore assente)
    start: int

    def to_dict(self) -> dict:
        return {
            "start_frame": self.start,
            "status_legend": {"0": "non tracciato", "1": "rilevato", "2": "stimato"},
            "status": self.status.tolist(),
            "boxes": [[None if np.isnan(v) else round(float(v), 1) for v in b]
                      for b in self.boxes],
        }


    @classmethod
    def from_dict(cls, d: dict) -> "Track":
        boxes = np.array([[np.nan if v is None else v for v in b] for b in d["boxes"]], dtype=float)
        return cls(boxes.reshape(-1, 4), np.array(d["status"], dtype=np.int8), d["start_frame"])


def _match(pred: np.ndarray, dets: np.ndarray, lost: int, min_iou: float) -> int | None:
    """Rilevamento piu' coerente con il riquadro predetto, o None.

    Accetta se l'IoU e' sufficiente oppure, soprattutto dopo frame persi, se il centro
    cade entro un raggio proporzionale all'altezza che cresce con i frame persi.
    """
    h = max(size(pred)[1], 1.0)
    gate = h * min(0.5 * (1 + lost / 10), 1.0)  # col tetto: non salta su una persona lontana
    best, best_cost = None, np.inf
    for i, d in enumerate(dets):
        ov = iou(pred, d)
        dist = float(np.linalg.norm(center(pred) - center(d)))
        if ov < min_iou and dist > gate:
            continue
        cost = (1 - ov) + dist / h
        if cost < best_cost:
            best, best_cost = i, cost
    return best


def _reacquire(anchor: np.ndarray, dets: np.ndarray) -> int | None:
    """Dopo una perdita lunga: il rilevamento che più si sovrappone all'ultimo riquadro buono.

    La soglia di altezza è più larga: nel frattempo l'atleta può essersi accovacciata.
    """
    scores = [iou(anchor, d) if size(d)[1] >= 0.45 * size(anchor)[1] else 0.0 for d in dets]
    return int(np.argmax(scores)) if scores and max(scores) >= 0.3 else None


def track_athlete(frames: Iterable[np.ndarray], detector: PersonDetector,
                  click: tuple[float, float], start: int = 0, *, min_iou: float = 0.2,
                  max_lost: int = 30, n_frames: int | None = None,
                  progress: Callable[[int], None] | None = None,
                  on_frame: Callable[[int, np.ndarray, int, np.ndarray], None] | None = None) -> Track:
    """Segue l'atleta cliccato a `start` per tutti i frame successivi.

    Ogni frame viene rilevato; l'associazione usa il riquadro predetto con la velocita'
    media recente. Un riquadro molto piu' basso dell'ultimo buono (atleta spezzato dal
    disco) viene scartato. Se l'atleta manca, il riquadro viene stimato (status 2) per
    `max_lost` frame, poi resta non tracciato (NaN), ma la ricerca continua: si riaggancia
    solo chi ricompare dove si trovava l'ultimo riquadro buono, non un'altra persona altrove.
    `n_frames` completa con NaN se il video finisce prima.
    `on_frame(i, riquadro, stato, frame)` e' chiamata appena il frame e' deciso: serve a stimare la posa
    nello stesso passaggio sul video.
    """
    boxes: list[np.ndarray] = []
    status: list[int] = []
    nan = np.full(4, np.nan)
    last: np.ndarray | None = None
    vel = np.zeros(4)
    lost = 0
    for i, frame in enumerate(frames):
        if i < start:
            boxes.append(nan)
            status.append(NOT_TRACKED)
            continue
        if last is not None and lost > max_lost:  # persa: cerca solo dove l'aveva vista
            dets = np.asarray(detector.detect(frame), dtype=float).reshape(-1, 4)
            m = _reacquire(anchor, dets)
            if m is None:
                boxes.append(nan)
                status.append(NOT_TRACKED)
            else:
                last = anchor = dets[m].copy()
                vel, lost = np.zeros(4), 0
                boxes.append(last.copy())
                status.append(DETECTED)
        elif last is None:
            dets = np.asarray(detector.detect(frame), dtype=float).reshape(-1, 4)
            last = anchor = dets[select_at_click(dets, click)].copy()
            boxes.append(last.copy())
            status.append(DETECTED)
        else:
            dets = np.asarray(detector.detect(frame), dtype=float).reshape(-1, 4)
            pred = last + vel
            dets = dets[[size(d)[1] >= MIN_HEIGHT * size(anchor)[1] for d in dets]]
            m = _match(pred, dets, lost, min_iou) if len(dets) else None
            if m is not None:
                new = dets[m].copy()
                vel = 0.5 * vel + 0.5 * (new - last)
                last, lost = new, 0
                anchor = new
                boxes.append(new.copy())
                status.append(DETECTED)
            else:
                lost += 1
                vel = vel * 0.8
                last = pred
                if lost <= max_lost:
                    boxes.append(pred.copy())
                    status.append(PREDICTED)
                else:
                    boxes.append(nan)
                    status.append(NOT_TRACKED)
        if on_frame and status[-1] != NOT_TRACKED:
            on_frame(i, boxes[-1], status[-1], frame)
        if progress:
            progress(i)
    if last is None:
        raise ValueError("Il frame di partenza non esiste nel video.")
    if n_frames is not None and len(boxes) < n_frames:
        pad = n_frames - len(boxes)
        boxes += [nan] * pad
        status += [NOT_TRACKED] * pad
    return Track(np.array(boxes), np.array(status, dtype=np.int8), start)


def merge_tracks(old: Track, new: Track) -> Track:
    """Unisce due tracking dello stesso video: prima di `new.start` vale `old`, dopo `new`."""
    if len(old.boxes) != len(new.boxes):
        return new
    k = new.start
    boxes = np.vstack([old.boxes[:k], new.boxes[k:]])
    status = np.concatenate([old.status[:k], new.status[k:]]).astype(np.int8)
    return Track(boxes, status, min(old.start, new.start))
