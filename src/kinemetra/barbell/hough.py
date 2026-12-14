"""Rilevatore provvisorio senza modello: cerchi (dischi visti di lato) con la trasformata di Hough.

Serve a provare tutto il flusso; e' sensibile a sfondo e luce. Sara' sostituito da un modello
addestrato dietro la stessa interfaccia `ObjectBackend`.
"""

from __future__ import annotations

import numpy as np

from kinemetra.barbell.base import Detection

MAX_SIDE = 480  # lato lungo di lavoro: la ricerca e' molto piu' veloce e basta a trovare i dischi


class HoughBackend:
    name = "hough-circles"

    def __init__(self, min_frac: float = 0.04, max_frac: float = 0.30, sensitivity: float = 40.0):
        self.min_frac, self.max_frac, self.sensitivity = min_frac, max_frac, sensitivity

    def detect(self, frame_bgr: np.ndarray) -> list[Detection]:
        import cv2

        h, w = frame_bgr.shape[:2]
        k = min(1.0, MAX_SIDE / max(h, w))
        small = cv2.resize(frame_bgr, None, fx=k, fy=k) if k < 1.0 else frame_bgr
        gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (9, 9), 2)
        sh = small.shape[0]
        found = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=sh / 8, param1=100,
                                 param2=self.sensitivity, minRadius=max(3, int(sh * self.min_frac)),
                                 maxRadius=int(sh * self.max_frac))
        if found is None:
            return []
        out = []
        for x, y, r in found[0]:
            x, y, r = float(x) / k, float(y) / k, float(r) / k
            out.append(Detection((x - r, y - r, x + r, y + r), 0.5, "plate"))
        return out
