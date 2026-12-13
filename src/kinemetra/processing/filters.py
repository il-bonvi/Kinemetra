"""Filtro passa-basso Butterworth a fase zero, applicato ai tratti validi."""

from __future__ import annotations

import numpy as np
from scipy.signal import butter, sosfiltfilt

MIN_SEGMENT = 16  # frame minimi per filtrare un tratto; i piu' corti restano grezzi


def lowpass_zero_phase(points: np.ndarray, valid: np.ndarray, fps: float, cutoff_hz: float,
                       order: int = 2) -> np.ndarray:
    """Filtra x e y di ogni punto sui tratti contigui validi; fuori dai tratti, valori grezzi.

    `order` e' l'ordine del filtro singolo: con sosfiltfilt (avanti e indietro) l'ordine
    effettivo raddoppia e il ritardo di fase e' nullo.
    """
    if not 0 < cutoff_hz < fps / 2:
        raise ValueError(f"Frequenza di taglio {cutoff_hz} Hz non valida per {fps:.1f} fps "
                         f"(deve essere tra 0 e {fps / 2:.1f}).")
    sos = butter(order, cutoff_hz, btype="low", fs=fps, output="sos")
    out = points.copy()
    n, p = valid.shape
    for j in range(p):
        v = valid[:, j]
        edges = np.diff(np.concatenate([[0], v.astype(int), [0]]))
        for a, b in zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)):
            if b - a < MIN_SEGMENT:
                continue
            for c in (0, 1):
                out[a:b, j, c] = sosfiltfilt(sos, points[a:b, j, c])
    return out
