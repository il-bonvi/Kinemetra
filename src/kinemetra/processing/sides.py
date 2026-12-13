"""Lato vicino alla camera e direzione verso cui e' rivolto l'atleta."""

from __future__ import annotations

import numpy as np

from kinemetra.pose.skeleton import INDEX

_SIDE_POINTS = ["shoulder", "elbow", "wrist", "hip", "knee", "ankle", "heel", "toe"]
MIN_FRAMES = 5


def near_side(points: np.ndarray) -> str:
    """'left' o 'right': il lato con confidenza media maggiore (quello visibile in una
    ripresa laterale; l'altro e' parzialmente nascosto)."""
    tracked = ~np.isnan(points[:, :, 0]).all(axis=1)
    if not tracked.any():
        raise ValueError("Nessun frame con punti per scegliere il lato.")
    score = {}
    for side, prefix in (("left", "l_"), ("right", "r_")):
        idx = [INDEX[prefix + n] for n in _SIDE_POINTS]
        score[side] = float(np.nanmean(points[tracked][:, idx, 2]))
    return "left" if score["left"] >= score["right"] else "right"


def facing(points: np.ndarray, side: str, conf_thr: float = 0.3) -> int:
    """+1 se l'atleta e' rivolto verso destra nell'immagine, -1 verso sinistra, 0 non noto.

    Principale: punta del piede rispetto al tallone del lato vicino (mediana sui frame
    affidabili); in mancanza, naso rispetto al collo.
    """
    p = "l_" if side == "left" else "r_"
    toe, heel = points[:, INDEX[p + "toe"]], points[:, INDEX[p + "heel"]]
    ok = (toe[:, 2] >= conf_thr) & (heel[:, 2] >= conf_thr)
    if ok.sum() >= MIN_FRAMES:
        return int(np.sign(np.median(toe[ok, 0] - heel[ok, 0])))
    nose, neck = points[:, INDEX["nose"]], points[:, INDEX["neck"]]
    ok = (nose[:, 2] >= conf_thr) & (neck[:, 2] >= conf_thr)
    if ok.sum() >= MIN_FRAMES:
        return int(np.sign(np.median(nose[ok, 0] - neck[ok, 0])))
    return 0
