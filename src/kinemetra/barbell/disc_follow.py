"""Segue il disco disegnato nei frame successivi: aiuto per annotare, da controllare a occhio.

Confronta solo i bordi in un anello attorno al contorno del disco: quando il disco ruota l'anello
non cambia (le scritte dentro sì). Il modello di confronto è sempre quello disegnato a mano, quindi
non accumula deriva; quando la somiglianza cala si ferma."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator
from dataclasses import replace

import cv2
import numpy as np

from kinemetra.barbell.shapes import PLATE, Disc

MIN_SCORE = 0.45          # somiglianza minima (-1..1) per fidarsi
RING = (0.88, 1.12)       # anello, in frazioni degli assi
SEARCH = 0.5              # quanto cercare attorno alla posizione prevista, in raggi
MAX_RADIUS = 90.0         # oltre, si lavora su un'immagine ridotta (più veloce)


def _edges(gray: np.ndarray, k: float) -> np.ndarray:
    if k < 1:
        gray = cv2.resize(gray, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    g = cv2.GaussianBlur(gray, (3, 3), 0).astype(np.float32)
    return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))


def _peak(line: np.ndarray, i: int) -> float:
    """Spostamento sotto il pixel del massimo (parabola sui tre valori)."""
    if not 0 < i < len(line) - 1:
        return 0.0
    a, b, c = (float(v) for v in line[i - 1:i + 2])
    d = a - 2 * b + c
    return 0.0 if d >= 0 else float(np.clip((a - c) / (2 * d), -0.5, 0.5))


class _Matcher:
    def __init__(self, gray: np.ndarray, disc: Disc) -> None:
        self.disc = disc
        self.k = min(1.0, MAX_RADIUS / disc.a)
        a, b = disc.a * self.k, disc.b * self.k
        self.half = int(math.ceil(a * RING[1])) + 2
        self.margin = max(int(round(a * SEARCH)), 8)
        self.pad = self.half + self.margin + 2
        cx, cy = disc.cx * self.k, disc.cy * self.k
        ix, iy, h = int(round(cx)), int(round(cy)), self.half
        self.offset = np.array([cx - ix, cy - iy])          # centro vero rispetto al pixel del modello
        edges = _edges(gray, self.k)
        padded = cv2.copyMakeBorder(edges, *[self.pad] * 4, cv2.BORDER_CONSTANT, value=0)
        y, x = iy + self.pad, ix + self.pad
        self.template = padded[y - h:y + h + 1, x - h:x + h + 1].copy()
        mask = np.zeros_like(self.template)
        center = (h + int(round(self.offset[0])), h + int(round(self.offset[1])))
        for scale, value in ((RING[1], 1.0), (RING[0], 0.0)):
            cv2.ellipse(mask, center, (max(int(a * scale), 1), max(int(b * scale), 1)),
                        disc.angle, 0, 360, value, -1)
        inside = cv2.copyMakeBorder(np.ones_like(edges), *[self.pad] * 4, cv2.BORDER_CONSTANT, value=0)
        self.mask = mask * inside[y - h:y + h + 1, x - h:x + h + 1]   # disco tagliato dal bordo video

    def find(self, gray: np.ndarray, x: float, y: float) -> tuple[float, float, float]:
        """(cx, cy, somiglianza) cercando attorno a (x, y)."""
        padded = cv2.copyMakeBorder(_edges(gray, self.k), *[self.pad] * 4, cv2.BORDER_CONSTANT, value=0)
        h, m = self.half, self.margin
        px = int(np.clip(round(x * self.k), 0, padded.shape[1] - 2 * self.pad - 1)) + self.pad
        py = int(np.clip(round(y * self.k), 0, padded.shape[0] - 2 * self.pad - 1)) + self.pad
        area = padded[py - h - m:py + h + m + 1, px - h - m:px + h + m + 1]
        res = cv2.matchTemplate(area, self.template, cv2.TM_CCOEFF_NORMED, mask=self.mask)
        res = np.where(np.isfinite(res) & (np.abs(res) <= 1.001), res, -1.0)
        j, i = np.unravel_index(int(np.argmax(res)), res.shape)
        cx = px - self.pad - m + i + _peak(res[j], i) + self.offset[0]
        cy = py - self.pad - m + j + _peak(res[:, i], j) + self.offset[1]
        return float(cx / self.k), float(cy / self.k), float(res[j, i])


def follow_disc(read: Callable[[int], np.ndarray | None], start: int, end: int, disc: Disc,
                keep: dict[int, Disc] | None = None) -> Iterator[tuple[int, Disc]]:
    """Da `start` (dov'è `disc`) fino a `end`: (frame, disco trovato con `auto=True`).

    I frame in `keep` sono disegnati a mano: non si toccano e da lì si riparte con quel disco.
    Si ferma al primo frame incerto o illeggibile."""
    first = read(start)
    if first is None or disc.kind != PLATE or disc.a <= 0:
        return
    keep = keep or {}
    match = _Matcher(first, disc)
    pos, velocity = np.array([disc.cx, disc.cy]), np.zeros(2)
    for i in range(start + 1, end + 1):
        gray = read(i)
        if gray is None:
            return
        if i in keep:
            mine = keep[i]
            velocity = np.array([mine.cx, mine.cy]) - pos
            pos = np.array([mine.cx, mine.cy])
            if mine.kind == PLATE and mine.a > 0:
                match = _Matcher(gray, mine)
            continue
        guess = pos + velocity
        x, y, score = match.find(gray, *guess)
        found = np.array([x, y])
        if score < MIN_SCORE or np.linalg.norm(found - guess) > SEARCH * match.disc.a * 0.9:
            return
        velocity, pos = found - pos, found
        yield i, replace(match.disc, cx=x, cy=y, follow=True, auto=True)
