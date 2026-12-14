"""Scala pixel -> millimetri. Valida solo con camera ferma e perpendicolare al piano
dell'alzata, e solo per oggetti a quella profondita'."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from kinemetra.barbell.base import Detection

PLATE_MM = 450.0  # disco olimpico standard; i bumper possono differire: va impostato per clip


@dataclass(frozen=True)
class Scale:
    mm_per_px: float
    method: str  # "plate", "reference", "segment"

    def __post_init__(self) -> None:
        if not (self.mm_per_px > 0 and math.isfinite(self.mm_per_px)):
            raise ValueError("Scala non valida: mm per pixel deve essere positivo.")


def from_reference(p1: tuple[float, float], p2: tuple[float, float], length_mm: float,
                   method: str = "reference") -> Scale:
    """Da due punti cliccati su una lunghezza nota (asta, riquadro, diametro del disco)."""
    d = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    if d <= 0 or length_mm <= 0:
        raise ValueError("Punti coincidenti o lunghezza non positiva.")
    return Scale(length_mm / d, method)


def from_plate(detections: list[Detection], diameter_mm: float = PLATE_MM) -> Scale:
    """Dal diametro mediano dei dischi rilevati (riquadro medio larghezza/altezza)."""
    sizes = [d.size for d in detections if d.size > 0]
    if not sizes:
        raise ValueError("Nessun disco rilevato: impossibile stimare la scala.")
    return Scale(diameter_mm / float(np.median(sizes)), "plate")


def from_sizes(sizes_px, diameter_mm: float = PLATE_MM) -> Scale:
    """Dalla mediana dei diametri in pixel (ignora NaN e valori non positivi)."""
    a = np.asarray(sizes_px, dtype=float)
    a = a[np.isfinite(a) & (a > 0)]
    if a.size == 0:
        raise ValueError("Nessun diametro disponibile per stimare la scala.")
    return Scale(diameter_mm / float(np.median(a)), "plate")
