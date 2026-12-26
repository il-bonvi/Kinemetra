"""Dai rilevamenti per frame alla traiettoria di un solo oggetto, riempita e filtrata."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kinemetra.barbell.base import Detection
from kinemetra.processing.filters import lowpass_zero_phase
from kinemetra.processing.gaps import fill_gaps

MIN_SCORE = 0.3
MAX_GAP_S = 0.2
CUTOFF_HZ = 8.0


@dataclass
class Trajectory:
    """Centro (x, y) in pixel per frame (y verso il basso), NaN dove non seguito."""
    xy: np.ndarray          # (n, 2) filtrato
    size: np.ndarray        # (n,) diametro in pixel, NaN dove non seguito
    valid: np.ndarray       # (n,) True dove il punto e' misurato o riempito
    fps: float
    label: str
    ring: np.ndarray | None = None  # (n, 3) ellisse del disco: semiasse lungo, corto, angolo (gradi)


def pick(detections: list[Detection], xy: tuple[float, float]) -> Detection:
    """L'oggetto cliccato: quello il cui riquadro contiene il punto (il piu' vicino al centro),
    altrimenti il piu' vicino purche' entro un diametro."""
    def dist(d: Detection) -> float:
        return float(np.hypot(d.center[0] - xy[0], d.center[1] - xy[1]))

    inside = [d for d in detections
              if d.box[0] <= xy[0] <= d.box[2] and d.box[1] <= xy[1] <= d.box[3]]
    if inside:
        return min(inside, key=dist)
    near = [d for d in detections if dist(d) <= d.size]
    if near:
        return min(near, key=dist)
    raise ValueError("Nessun oggetto vicino al clic.")


def follow(per_frame: list[list[Detection]], start_frame: int, start_xy: tuple[float, float],
           label: str | None = None, min_score: float = MIN_SCORE, max_jump: float = 0.35,
           size_tol: float = 0.3, max_miss: int = 30):
    """Segue l'oggetto cliccato, avanti e indietro dal frame di partenza.

    Di frame in frame accetta solo un rilevamento della stessa etichetta, di dimensione simile
    a quella dell'oggetto (entro `size_tol`) e vicino alla posizione prevista: al massimo
    `max_jump` diametri per frame, di piu' dopo i frame persi. Dopo `max_miss` frame persi di
    fila si ferma: non riaggancia un altro oggetto lontano.
    Restituisce (centri (n,2), diametri (n,), etichetta)."""
    n = len(per_frame)
    xy = np.full((n, 2), np.nan)
    size = np.full(n, np.nan)

    def cands(i: int) -> list[Detection]:
        return [d for d in per_frame[i] if d.score >= min_score and (label is None or d.label == label)]

    first = min(cands(start_frame), default=None,
                key=lambda d: np.hypot(d.center[0] - start_xy[0], d.center[1] - start_xy[1]))
    if first is None:
        raise ValueError("Nessun oggetto rilevato nel frame di partenza.")
    xy[start_frame], size[start_frame] = first.center, first.size
    chosen = first.label

    for step in (1, -1):
        last, vel, miss = np.array(first.center), np.zeros(2), 0
        ref = first.size
        i = start_frame + step
        while 0 <= i < n and miss <= max_miss:
            pred = last + vel
            reach = min(max_jump * (1 + miss), 1.5) * ref
            ok = [d for d in cands(i) if d.label == chosen and abs(d.size / ref - 1) <= size_tol
                  and np.hypot(d.center[0] - pred[0], d.center[1] - pred[1]) <= reach]
            best = min(ok, default=None, key=lambda d: np.hypot(d.center[0] - pred[0], d.center[1] - pred[1])
                       + ref * abs(d.size / ref - 1))
            if best is not None:
                c = np.array(best.center)
                vel = (c - last) if miss == 0 else (c - last) / (miss + 1)
                last, miss = c, 0
                ref = 0.9 * ref + 0.1 * best.size     # il diametro cambia piano con la profondita'
                xy[i], size[i] = c, best.size
            else:
                miss += 1
                last, vel = pred, vel * 0.8
            i += step
    return xy, size, chosen


def reject_outliers(xy: np.ndarray, size: np.ndarray, window: int = 9) -> np.ndarray:
    """Toglie (NaN) i punti lontani dalla mediana mobile: scarto > max(3 MAD, 0,15 diametri)."""
    out = xy.copy()
    n, half = len(xy), window // 2
    ref = float(np.nanmedian(size)) if np.isfinite(size).any() else 0.0
    for i in range(n):
        if np.isnan(xy[i, 0]):
            continue
        w = xy[max(0, i - half): i + half + 1]
        w = w[~np.isnan(w[:, 0])]
        if len(w) < 3:
            continue
        med = np.median(w, axis=0)
        mad = np.median(np.abs(w - med), axis=0) * 1.4826
        if np.any(np.abs(xy[i] - med) > np.maximum(3 * mad, 0.15 * ref)):
            out[i] = np.nan
    return out


def build_trajectory(per_frame: list[list[Detection]], start_frame: int,
                     start_xy: tuple[float, float], fps: float, label: str | None = None,
                     cutoff_hz: float = CUTOFF_HZ, max_gap_s: float = MAX_GAP_S) -> Trajectory:
    """Segue, riempie i buchi brevi e filtra (Butterworth a fase zero)."""
    xy, size, chosen = follow(per_frame, start_frame, start_xy, label)
    xy = reject_outliers(xy, size)
    n = len(xy)
    pts = np.zeros((n, 1, 3))
    pts[:, 0, :2] = xy
    pts[:, 0, 2] = (~np.isnan(xy[:, 0])).astype(float)
    invalid = np.isnan(xy[:, 0])[:, None]
    pts, still = fill_gaps(pts, invalid, max(1, int(round(max_gap_s * fps))))
    valid = ~still[:, 0]
    out = lowpass_zero_phase(pts[:, :, :2], valid[:, None],
                             fps, cutoff_hz)[:, 0, :]
    out[~valid] = np.nan
    return Trajectory(out, size, valid, fps, chosen)
