"""Metriche dell'attrezzo in unita' reali (2D, piano dell'immagine; y positiva verso l'alto)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from kinemetra.barbell.scale import Scale
from kinemetra.barbell.trajectory import Trajectory


@dataclass
class BarMetrics:
    t: np.ndarray            # s dal primo frame
    x_m: np.ndarray          # m, destra positiva
    y_m: np.ndarray          # m, alto positivo, zero al punto piu' basso
    vy: np.ndarray           # m/s verticale (positiva = sale)
    speed: np.ndarray        # m/s modulo
    path_m: float            # lunghezza percorsa
    range_m: float           # escursione verticale (punto piu' alto - piu' basso)
    horizontal_m: float      # escursione orizzontale
    i_low: int               # frame del punto piu' basso
    i_high: int              # frame del punto piu' alto dopo quello basso
    up_time_s: float
    up_mean_ms: float        # velocita' media di salita, dal punto basso all'alto
    up_peak_ms: float
    down_peak_ms: float      # velocita' massima di discesa (positiva) prima del punto basso


def bar_metrics(traj: Trajectory, scale: Scale) -> BarMetrics:
    """Metriche sul tratto seguito. Salita = dal punto piu' basso al piu' alto che segue."""
    ok = traj.valid
    if ok.sum() < 3:
        raise ValueError("Traiettoria troppo corta per calcolare metriche.")
    m = scale.mm_per_px / 1000.0
    n = len(traj.xy)
    t = np.arange(n) / traj.fps
    x = traj.xy[:, 0] * m
    y = -traj.xy[:, 1] * m
    idx = np.flatnonzero(ok)
    # velocita' su indici validi (i buchi lunghi non vengono attraversati)
    vx = np.full(n, np.nan)
    vy = np.full(n, np.nan)
    for a, b in _runs(ok):
        if b - a >= 2:
            vx[a:b] = np.gradient(x[a:b], t[a:b])
            vy[a:b] = np.gradient(y[a:b], t[a:b])
    speed = np.hypot(vx, vy)
    y0 = np.nanmin(y)
    y = y - y0
    i_low = int(idx[np.argmin(y[idx])])
    after = idx[idx >= i_low]
    i_high = int(after[np.argmax(y[after])])
    seg = np.arange(i_low, i_high + 1)
    up = vy[seg][~np.isnan(vy[seg])]
    before = vy[idx[idx <= i_low]]
    dxy = np.hypot(np.diff(x[idx]), np.diff(y[idx]))
    up_time = float(t[i_high] - t[i_low])
    return BarMetrics(
        t=t, x_m=x, y_m=y, vy=vy, speed=speed,
        path_m=float(dxy.sum()),
        range_m=float(np.nanmax(y) - np.nanmin(y)),
        horizontal_m=float(np.nanmax(x) - np.nanmin(x)),
        i_low=i_low, i_high=i_high, up_time_s=up_time,
        up_mean_ms=float((y[i_high] - y[i_low]) / up_time) if up_time > 0 else float("nan"),
        up_peak_ms=float(up.max()) if up.size else float("nan"),
        down_peak_ms=float(-before.min()) if before.size and before.min() < 0 else 0.0,
    )


def _runs(ok: np.ndarray):
    edges = np.diff(np.concatenate([[0], ok.astype(int), [0]]))
    return zip(np.flatnonzero(edges == 1), np.flatnonzero(edges == -1))


def write_bar_csv(path: Path, bm: BarMetrics) -> None:
    """CSV per frame: t, x, y, velocita' verticale, modulo."""
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "x_m", "y_m", "vy_m_s", "speed_m_s"])
        for row in zip(bm.t, bm.x_m, bm.y_m, bm.vy, bm.speed):
            w.writerow(["" if np.isnan(v) else f"{v:.5f}" for v in row])
