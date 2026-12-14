"""Interfaccia del rilevatore di attrezzi: ogni modello sta dietro `ObjectBackend`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass(frozen=True)
class Detection:
    """Un oggetto rilevato in un frame: riquadro (x1, y1, x2, y2) in pixel."""
    box: tuple[float, float, float, float]
    score: float
    label: str

    @property
    def center(self) -> tuple[float, float]:
        x1, y1, x2, y2 = self.box
        return (x1 + x2) / 2, (y1 + y2) / 2

    @property
    def size(self) -> float:
        """Diametro stimato: media di larghezza e altezza (un disco di fianco e' un cerchio)."""
        x1, y1, x2, y2 = self.box
        return ((x2 - x1) + (y2 - y1)) / 2


class ObjectBackend(Protocol):
    name: str  # identificativo del modello

    def detect(self, frame_bgr: np.ndarray) -> list[Detection]:
        """Tutti gli attrezzi visibili nel frame, con etichetta (plate, barbell, dumbbell...)."""
        ...
