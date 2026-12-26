"""Dischi disegnati per frame (`<video>.discs.json`), con annulla/ripeti e interpolazione.

I frame disegnati sono la verità; tra due di essi il disco seguito è interpolato, ma solo dentro lo
stesso tratto (`span` = primo e ultimo frame di una ripetizione). Dopo l'ultimo (e prima del primo)
non c'è misura: l'editor mostra solo una proposta da confermare."""

from __future__ import annotations

import json
import math
from bisect import bisect_right
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator

from kinemetra.barbell.shapes import Disc
from kinemetra.barbell.trajectory import CUTOFF_HZ, Trajectory
from kinemetra.processing.filters import lowpass_zero_phase

VERSION = 1
LABEL = "disegnato"
Span = tuple[int, int]


class Annotations:
    def __init__(self, frames: dict[int, list[Disc]] | None = None) -> None:
        self.frames: dict[int, list[Disc]] = dict(frames or {})
        self._undo: list[list[tuple[int, list[Disc]]]] = []   # ogni voce = una modifica (anche di più frame)
        self._redo: list[list[tuple[int, list[Disc]]]] = []
        self._tracks: dict = {}                               # span -> valori interpolati

    # --- modifiche ---------------------------------------------------------------------
    def _put(self, i: int, discs: list[Disc]) -> None:
        if discs:
            self.frames[i] = list(discs)
        else:
            self.frames.pop(i, None)
        self._tracks.clear()

    def _apply(self, changes: list[tuple[int, list[Disc]]]) -> list[tuple[int, list[Disc]]]:
        """Applica e restituisce com'era prima."""
        before = [(i, self.frames.get(i, [])) for i, _d in changes]
        for i, discs in changes:
            self._put(i, discs)
        return before

    def _edit(self, changes: list[tuple[int, list[Disc]]]) -> None:
        self._undo.append(self._apply(changes))
        self._redo.clear()

    def set_frame(self, i: int, discs: list[Disc]) -> bool:
        if self.frames.get(i, []) == list(discs):
            return False
        self._edit([(i, list(discs))])
        return True

    def set_frames(self, frames: dict[int, list[Disc]]) -> None:
        """Più frame in un colpo (un solo annulla)."""
        if frames:
            self._edit([(i, list(d)) for i, d in sorted(frames.items())])

    def marked(self, span: Span | None = None) -> list[int]:
        """Frame disegnati, in ordine (solo quelli del tratto, se indicato)."""
        return sorted(i for i in self.frames if span is None or span[0] <= i <= span[1])

    def clear(self, span: Span) -> int:
        """Toglie i disegni di tutti i frame del tratto (un solo annulla). Restituisce quanti frame."""
        found = self.marked(span)
        if found:
            self._edit([(i, []) for i in found])
        return len(found)

    def _swap(self, src: list, dst: list) -> int | None:
        if not src:
            return None
        changes = src.pop()
        dst.append(self._apply(changes))
        return changes[0][0]

    def undo(self) -> int | None:
        """Primo frame modificato, oppure None se non c'è nulla da annullare."""
        return self._swap(self._undo, self._redo)

    def redo(self) -> int | None:
        return self._swap(self._redo, self._undo)

    # --- lettura -----------------------------------------------------------------------
    def keyframes(self, span: Span | None = None) -> list[int]:
        """Frame in cui è disegnato il disco da seguire."""
        return [i for i in self.marked(span) if any(x.follow for x in self.frames[i])]

    def _followed(self, i: int) -> Disc:
        return next(d for d in self.frames[i] if d.follow)

    def track(self, span: Span | None = None):
        """(primo frame, array (n, 5): cx, cy, raggio medio, due componenti di schiacciamento)."""
        if span not in self._tracks:
            keys = self.keyframes(span)
            if not keys:
                return None
            values = np.array([_vector(self._followed(i)) for i in keys])
            frames = np.arange(keys[0], keys[-1] + 1)
            out = values if len(keys) == 1 else PchipInterpolator(keys, values, axis=0)(frames)
            self._tracks[span] = keys[0], out
        return self._tracks[span]

    def followed_at(self, i: int, span: Span | None = None) -> Disc | None:
        """Disco seguito nel frame i, disegnato o interpolato; None fuori dal tratto disegnato."""
        t = self.track(span)
        if t is None or not 0 <= i - t[0] < len(t[1]):
            return None
        if i in self.frames and any(d.follow for d in self.frames[i]):
            return self._followed(i)
        keys = self.keyframes(span)
        kind = self._followed(keys[bisect_right(keys, i) - 1]).kind
        return _disc(t[1][i - t[0]], kind)

    def shown(self, i: int, span: Span | None = None) -> tuple[list[Disc], bool]:
        """(dischi da mostrare nel frame, True se salvati; False = proposta).

        Proposta: il disco seguito (interpolato, o l'ultimo disegnato) e gli altri dischi del frame
        disegnato più vicino prima. Un tratto ancora vuoto riprende la forma dal resto del video."""
        if i in self.frames:
            return list(self.frames[i]), True
        marked = self.marked(span) or self.marked()
        if not marked:
            return [], False
        near = marked[max(bisect_right(marked, i) - 1, 0)]
        others = [d for d in self.frames[near] if not d.follow]
        lead = self.followed_at(i, span)
        keys = self.keyframes(span) or self.keyframes()
        if lead is None and keys:
            lead = self._followed(keys[max(bisect_right(keys, i) - 1, 0)])
        return ([lead] if lead else []) + others, False

    def trajectory(self, n: int, fps: float, spans: list[Span] | None = None,
                   cutoff_hz: float = CUTOFF_HZ) -> Trajectory | None:
        """Traiettoria dei tratti indicati (tutto il video se None): ognuno interpolato e filtrato da sé."""
        xy, size = np.full((n, 2), np.nan), np.full(n, np.nan)
        ring = np.full((n, 3), np.nan)
        for span in [None] if spans is None else spans:
            t = self.track(span)
            if t is None:
                continue
            first, values = t
            m = max(0, min(len(values), n - first))
            if m == 0:
                continue
            part = values[:m]
            smooth = lowpass_zero_phase(part[:, None, :2], np.ones((m, 1), bool), fps, cutoff_hz)[:, 0, :]
            xy[first:first + m] = smooth
            mean, half = part[:, 2], np.hypot(part[:, 3], part[:, 4])
            angle = np.degrees(np.arctan2(part[:, 4], part[:, 3])) / 2 % 180.0
            ring[first:first + m] = np.column_stack([mean + half, np.maximum(mean - half, 0.0), angle])
            diam = 2 * (mean + half)
            size[first:first + m] = np.where(diam > 0, diam, np.nan)
        valid = ~np.isnan(xy[:, 0])
        if not valid.any():
            return None
        return Trajectory(xy, size, valid, fps, LABEL, ring)


def with_follow(discs: list[Disc], index: int) -> list[Disc]:
    """Solo il disco `index` è quello da seguire."""
    return [replace(d, follow=k == index) for k, d in enumerate(discs)]


def _vector(d: Disc) -> list[float]:
    # lo schiacciamento come vettore (angolo doppio): un cerchio non ha direzione, 179° e 1° sono vicini
    half, t = (d.a - d.b) / 2, math.radians(2 * d.angle)
    return [d.cx, d.cy, (d.a + d.b) / 2, half * math.cos(t), half * math.sin(t)]


def _disc(v, kind: str) -> Disc:
    cx, cy, mean, x, y = (float(q) for q in v)
    half = math.hypot(x, y)
    angle = (math.degrees(math.atan2(y, x)) / 2) % 180.0 if half > 1e-9 else 0.0
    return Disc(cx, cy, mean + half, mean - half, angle, kind, True)


def annotation_path(video: str | Path) -> Path:
    return Path(video).with_suffix(".discs.json")


def save_annotations(video: str | Path, ann: Annotations) -> Path:
    path = annotation_path(video)
    data = {"version": VERSION,
            "frames": {str(i): [asdict(d) for d in ann.frames[i]] for i in sorted(ann.frames)}}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)
    return path


def load_annotations(video: str | Path) -> Annotations:
    """Vuote se il file non c'è; ValueError se c'è ma non si legge (per non sovrascriverlo alla cieca)."""
    path = annotation_path(video)
    if not path.is_file():
        return Annotations()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != VERSION:
            raise ValueError("versione diversa")
        return Annotations({int(i): [Disc(**d) for d in discs] for i, discs in data["frames"].items()})
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        raise ValueError(f"{path.name} non leggibile ({exc})") from exc
