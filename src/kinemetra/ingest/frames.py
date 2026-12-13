"""Lettura dei frame del video di lavoro (richiede l'extra `pose`: OpenCV)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import numpy as np


def _cv2():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError('OpenCV non installato: esegui pip install -e ".[pose]"') from exc
    return cv2


def iter_frames(path: str | Path) -> Iterator[np.ndarray]:
    """Frame BGR in ordine; il video deve essere quello convertito (CFR)."""
    cap = _cv2().VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Impossibile aprire il video: {path}")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                return
            yield frame
    finally:
        cap.release()


def read_frame(path: str | Path, index: int) -> np.ndarray:
    for i, frame in enumerate(iter_frames(path)):
        if i == index:
            return frame
    raise ValueError(f"Il video non ha il frame {index}.")
