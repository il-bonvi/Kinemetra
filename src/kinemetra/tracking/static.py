"""Atleta ferma sul posto: rilevatore a campione e un solo riquadro che copre tutte le posizioni."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np

from kinemetra.tracking.boxes import center, iou, select_at_click, size
from kinemetra.tracking.tracker import DETECTED, NOT_TRACKED, Track

EVERY = 15         # un rilevamento ogni tanti frame
MAX_MISSES = 8     # campioni di fila senza l'atleta al suo posto (2 s a 60 fps)


def static_track(frames: Iterable[np.ndarray], detector, click: tuple[float, float],
                 start: int, n: int) -> Track | None:
    """Tracking a riquadro fisso, oppure None se l'atleta si sposta (serve quello frame per frame)."""
    ref = None
    found, samples, misses, worst = [], 0, 0, 0
    for i, frame in enumerate(frames):
        if i < start or (i - start) % EVERY:
            continue
        dets = np.asarray(detector.detect(frame), dtype=float).reshape(-1, 4)
        if ref is None:
            ref = dets[select_at_click(dets, click)].copy()
        h = size(ref)[1]
        # "al suo posto": piedi alla stessa altezza e centro vicino
        here = [d for d in dets if abs(d[3] - ref[3]) < 0.1 * h
                and abs(center(d)[0] - center(ref)[0]) < 0.35 * h and iou(ref, d) >= 0.2]
        samples += 1
        if here:
            found.append(max(here, key=lambda d: iou(ref, d)))
            misses = 0
        else:
            misses += 1
            worst = max(worst, misses)
    if ref is None or len(found) < 0.75 * samples or worst > MAX_MISSES:
        return None
    b = np.array(found)
    lo, hi = b[:, :2].min(axis=0), b[:, 2:].max(axis=0)
    pad = 0.04 * (hi - lo)
    boxes = np.full((n, 4), np.nan)
    boxes[start:] = np.r_[lo - pad, hi + pad]
    status = np.full(n, NOT_TRACKED, np.int8)
    status[start:] = DETECTED
    return Track(boxes, status, start)
