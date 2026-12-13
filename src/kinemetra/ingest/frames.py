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


class FrameReader:
    """Accesso casuale ai frame del video di lavoro (per il player).

    I salti brevi in avanti si fanno leggendo, gli altri con un seek: con GOP corto e' rapido.
    """

    _MAX_SKIP = 30

    def __init__(self, path: str | Path) -> None:
        cv2 = _cv2()
        self._cap = cv2.VideoCapture(str(path))
        if not self._cap.isOpened():
            raise ValueError(f"Impossibile aprire il video: {path}")
        self._cv2 = cv2
        self._pos = 0  # indice del prossimo frame che cap.read() restituirebbe

    def read(self, index: int) -> np.ndarray | None:
        """Frame BGR `index`, o None se non leggibile."""
        if index != self._pos:
            if self._pos < index <= self._pos + self._MAX_SKIP:
                while self._pos < index and self._cap.grab():
                    self._pos += 1
            if index != self._pos:
                self._cap.set(self._cv2.CAP_PROP_POS_FRAMES, index)
                self._pos = index
        ok, frame = self._cap.read()
        if not ok:
            return None
        self._pos += 1
        return frame

    def close(self) -> None:
        self._cap.release()
