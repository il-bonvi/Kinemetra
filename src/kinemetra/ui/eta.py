"""Tempo stimato alla fine di un lavoro, dalla frazione completata e dal tempo trascorso."""

from __future__ import annotations

import time

MIN_FRACTION = 0.03     # prima di così la stima sarebbe solo rumore
MIN_SECONDS = 2.0


def format_eta(seconds: float) -> str:
    s = max(0, int(round(seconds)))
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


class Eta:
    def __init__(self, clock=time.monotonic) -> None:
        self._clock = clock
        self.reset()

    def reset(self) -> None:
        self._t0 = self._clock()
        self._last = 0.0

    def update(self, fraction: float) -> str | None:
        """Testo «mancano m:ss», o None se è presto per stimare (o la durata non è nota)."""
        if fraction < 0:
            return None
        if fraction < self._last - 0.2:                 # nuova fase: la stima riparte
            self._t0 = self._clock()
        self._last = fraction
        elapsed = self._clock() - self._t0
        if fraction < MIN_FRACTION or elapsed < MIN_SECONDS or fraction >= 1.0:
            return None
        return f"mancano {format_eta(elapsed * (1 - fraction) / fraction)}"
