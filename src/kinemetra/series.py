"""Tutte le rep di una serie sullo stesso asse 0-100 % (senza interfaccia).

Ogni rep e' portata da inizio a fine sullo stesso asse: si vede la forma del movimento, non la durata
(che va letta a parte). Media e dispersione usano solo i campioni affidabili. Angoli 2D.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kinemetra.compare import N_SAMPLES, Lift

MIN_MEAN, MIN_SPREAD = 2, 3      # rep affidabili che servono in un punto per media e dispersione


@dataclass
class Series:
    x: np.ndarray                        # 0-100 % dell'alzata
    keys: list[str]
    curves: dict[str, np.ndarray]        # angolo -> (rep, campioni)
    unreliable: dict[str, np.ndarray]    # angolo -> (rep, campioni)
    mean: dict[str, np.ndarray]          # NaN dove le rep affidabili sono troppo poche
    sd: dict[str, np.ndarray]


def build_series(lifts: list[Lift]) -> Series:
    """`lifts`: le rep dello stesso video, in ordine."""
    if len(lifts) < 2:
        raise ValueError("Per la serie servono almeno 2 rep: segnale nel video (I, O, poi M).")
    keys = [k for k in lifts[0].values if all(k in lift.values for lift in lifts)]
    x = np.linspace(0, 100, N_SAMPLES)
    out = Series(x, keys, {}, {}, {}, {})
    for k in keys:
        curves, unsure = [], []
        for lift in lifts:
            lift.validate()
            frames = lift.start + x / 100 * (lift.end - lift.start)
            index = np.arange(len(lift.values[k]))
            curves.append(np.interp(frames, index, lift.values[k]))
            unsure.append(np.interp(frames, index, lift.unreliable[k].astype(float)) > 0)
        out.curves[k], out.unreliable[k] = np.array(curves), np.array(unsure)
        good = np.where(out.unreliable[k], np.nan, out.curves[k])
        count = np.isfinite(good).sum(axis=0)
        total = np.where(np.isfinite(good), good, 0.0).sum(axis=0)
        mean = np.where(count >= MIN_MEAN, total / np.maximum(count, 1), np.nan)
        square = np.where(np.isfinite(good), (good - mean) ** 2, 0.0).sum(axis=0)
        out.mean[k] = mean
        out.sd[k] = np.where(count >= MIN_SPREAD, np.sqrt(square / np.maximum(count - 1, 1)), np.nan)
    return out
