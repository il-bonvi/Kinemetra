"""PoseBackend: interfaccia unica verso i modelli di pose."""

from __future__ import annotations

from typing import Protocol

import numpy as np


class PoseBackend(Protocol):
    name: str  # identificativo del modello, salvato nella cache

    def estimate(self, frame_bgr: np.ndarray, box: np.ndarray) -> np.ndarray:
        """Punti dell'atleta nel riquadro `box` (x1, y1, x2, y2).

        Restituisce (N_POINTS, 3) nello scheletro canonico: x, y in pixel e
        confidenza in [0, 1].
        """
        ...
