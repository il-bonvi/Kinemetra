"""Inquadratura degli scheletri sovrapposti: la stessa per tutta l'alzata (`room`: DuelRoom)."""

from __future__ import annotations

import numpy as np

from kinemetra.superpose import superpose
from kinemetra.ui.duel_bar import place


def fit_box(room) -> None:
    """Riquadro che contiene tutti, con margine: muovendo la scala la vista resta ferma."""
    ref = room.compared[0][1]
    room.room_for = {}
    boxes, extra = [], []
    for n, (slot, lift) in enumerate(room.compared):
        scale = 1.0
        if n:
            scale = max(room.size.of(slot) * 1.05, 1.3) if room.overlaid else 1.0
            room.room_for[slot] = scale
            boxes.append(superpose(ref, lift, "linear", scale).box())
        if slot.track is None:                                        # il bilanciere non deve uscire
            continue
        flip = lift.facing * ref.facing < 0
        moved = place((slot.track.xy[lift.start:lift.end + 1], None, (0.0, 0.0, 0.0), None),
                      room.origins[slot], flip, scale)[0]
        moved = moved[np.isfinite(moved).all(axis=1)]
        if len(moved):
            extra.append((moved[:, 0].min(), moved[:, 0].max(), moved[:, 1].min(), moved[:, 1].max()))
    x0, x1, y0, y1 = np.array(boxes + extra).T
    room.canvas.set_box((float(x0.min()), float(x1.max()), float(y0.min()), float(y1.max())))
