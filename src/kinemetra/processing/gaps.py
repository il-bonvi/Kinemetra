"""Riempimento dei buchi brevi: solo dove la confidenza e' bassa e per tratti brevi."""

from __future__ import annotations

import numpy as np


def invalid_mask(points: np.ndarray, conf_thr: float) -> np.ndarray:
    """(n, p) True dove il punto non e' affidabile: confidenza bassa o coordinate NaN."""
    return (points[..., 2] < conf_thr) | np.isnan(points[..., :2]).any(axis=-1)


def fill_gaps(points: np.ndarray, invalid: np.ndarray, max_gap: int) -> tuple[np.ndarray, np.ndarray]:
    """Interpola linearmente i tratti non validi lunghi al piu' `max_gap` frame.

    Il tratto deve avere un frame valido da entrambi i lati. Restituisce i punti con i
    buchi riempiti e la maschera dei punti ancora non validi; i tratti piu' lunghi restano
    come misurati (confidenza bassa). I valori NaN dei tratti non riempiti restano NaN.
    """
    out = points.copy()
    still = invalid.copy()
    n, p = invalid.shape
    t = np.arange(n)
    for j in range(p):
        bad = invalid[:, j]
        if not bad.any() or bad.all():
            continue
        edges = np.diff(np.concatenate([[0], bad.astype(int), [0]]))
        for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):  # [a, b)
            if a == 0 or b == n or (b - a) > max_gap:
                continue
            for c in (0, 1):
                out[a:b, j, c] = np.interp(t[a:b], [a - 1, b], [out[a - 1, j, c], out[b, j, c]])
            still[a:b, j] = False
    return out, still
