"""Frame in scala di grigi da un video, veloce se letti in ordine."""

from __future__ import annotations

from pathlib import Path

import cv2


class GrayReader:
    def __init__(self, video: str | Path) -> None:
        self._cap = cv2.VideoCapture(str(video))
        self._next = 0

    def read(self, i: int):
        """Frame i in grigio, o None se non si legge."""
        if i != self._next:
            self._cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, frame = self._cap.read()
        self._next = i + 1
        return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if ok else None

    def close(self) -> None:
        self._cap.release()
