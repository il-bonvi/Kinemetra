"""Utilita' sui riquadri (x1, y1, x2, y2) e selezione col click."""

from __future__ import annotations

import numpy as np

CLICK_TOLERANCE = 0.25  # click fuori dai riquadri: accettato entro 25% dell'altezza


def iou(a: np.ndarray, b: np.ndarray) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return float(inter / union) if union > 0 else 0.0


def center(b: np.ndarray) -> np.ndarray:
    return np.array([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2])


def size(b: np.ndarray) -> np.ndarray:
    return np.array([b[2] - b[0], b[3] - b[1]])


def select_at_click(boxes: np.ndarray, point: tuple[float, float]) -> int:
    """Indice del riquadro scelto con il click.

    Tra i riquadri che contengono il punto vince quello il cui centro e' piu' vicino
    (in proporzione alla sua dimensione): con persone sovrapposte non vince il riquadro
    piu' piccolo, che sarebbe quasi sempre lo sfondo. Senza riquadri contenenti il punto
    si accetta il piu' vicino entro CLICK_TOLERANCE; altrimenti ValueError.
    """
    boxes = np.asarray(boxes, dtype=float).reshape(-1, 4)
    if len(boxes) == 0:
        raise ValueError("Nessuna persona rilevata nel frame di partenza.")
    p = np.asarray(point, dtype=float)
    best, best_d = None, np.inf
    for i, b in enumerate(boxes):
        inside = b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]
        d = float(np.linalg.norm((p - center(b)) / np.maximum(size(b), 1e-6)))
        if inside and d < best_d:
            best, best_d = i, d
    if best is not None:
        return best
    dists = [float(np.linalg.norm(p - center(b)) / max(size(b)[1], 1e-6)) for b in boxes]
    i = int(np.argmin(dists))
    if dists[i] > CLICK_TOLERANCE + 0.5:  # centro entro mezza altezza + tolleranza
        raise ValueError("Il click non e' vicino a nessuna persona rilevata.")
    return i
