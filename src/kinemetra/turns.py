"""Punti di inversione dell'altezza di un'articolazione: dove smette di salire e scende, o il contrario.

Servono a trovare i momenti di un'alzata (fine tirata, fondo dell'incastro...) senza presumere
quale alzata sia. Senza interfaccia.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kinemetra.pose.skeleton import INDEX

MIN_TRAVEL = 0.1        # escursione minima, in frazione del busto: sotto è un tremolio


@dataclass(frozen=True)
class Turn:
    frame: int
    top: bool           # True: punto alto (poi scende); False: punto basso (poi risale)
    number: int         # da 1, dentro la sua rep


def turning_points(height: np.ndarray, threshold: float) -> list[tuple[int, bool]]:
    """[(indice, è un punto alto)]: un estremo vale quando poi si torna indietro di almeno `threshold`.
    Il primo e l'ultimo campione non sono inversioni."""
    out: list[tuple[int, bool]] = []
    if len(height) < 3 or threshold <= 0:
        return out
    low = high = 0
    rising: bool | None = None                  # ancora non si sa da che parte va
    for i, v in enumerate(height):
        if v > height[high]:
            high = i
        if v < height[low]:
            low = i
        if rising is not False and height[high] - v >= threshold:
            if 0 < high:
                out.append((high, True))
            rising, low = False, i
        elif rising is not True and v - height[low] >= threshold:
            if 0 < low:
                out.append((low, False))
            rising, high = True, i
    return out


def joint_turns(points: np.ndarray, bad: np.ndarray, side: str, spans, joint: str = "hip") -> list[Turn]:
    """Inversioni dell'articolazione (lato vicino) in ogni rep; senza rep, in tutto il video.

    `points` (frame, punti, 2+) in pixel del video (y verso il basso)."""
    i, shoulder, hip = (INDEX[f"{side[0]}_{name}"] for name in (joint, "shoulder", "hip"))
    torso = np.linalg.norm(points[:, shoulder, :2] - points[:, hip, :2], axis=1)
    torso = torso[np.isfinite(torso)]
    if not torso.size:
        return []
    threshold = MIN_TRAVEL * float(np.median(torso))
    out: list[Turn] = []
    for start, end in list(spans) or [(0, len(points) - 1)]:
        height = -points[start:end + 1, i, 1].astype(float)
        good = np.isfinite(height) & ~bad[start:end + 1, i]
        if good.sum() < 3:
            continue
        x = np.arange(len(height))
        height = np.interp(x, x[good], height[good])
        out += [Turn(start + f, top, n) for n, (f, top) in enumerate(turning_points(height, threshold), 1)]
    return out
