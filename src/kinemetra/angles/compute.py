"""Calcolo degli angoli di un preset a partire dai punti elaborati."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kinemetra.angles.geometry import (joint_angle, lines_angle, segment_horizontal,
                                       segment_vertical)
from kinemetra.angles.preset import Preset, resolve_point
from kinemetra.processing.pipeline import Processed


@dataclass
class AngleResult:
    values: dict[str, np.ndarray]       # id -> (n,) gradi, NaN dove manca un punto
    unreliable: dict[str, np.ndarray]   # id -> (n,) True se un punto e' non affidabile o del lato lontano
    facing: int
    sides: tuple[str, ...]
    internal: bool


def _sides(requested: str, near: str) -> tuple[str, ...]:
    if requested == "auto":
        return (near,)
    if requested == "both":
        return ("left", "right")
    return (requested,)


def compute_angles(proc: Processed, preset: Preset, *, side: str | None = None,
                   facing: int | None = None, internal: bool = False) -> AngleResult:
    """Angoli 2D nel piano dell'immagine. `side` e `facing` sovrascrivono preset e rilevamento.

    Con un solo lato gli id restano quelli del preset; con "both" diventano `id_l` e `id_r`.
    I punti del lato lontano dalla camera sono marcati non affidabili.
    """
    f = facing if facing is not None else proc.facing
    if f not in (-1, 1):
        raise ValueError("Direzione dell'atleta non nota: indicala con --facing right|left.")
    sides = _sides(side or preset.side, proc.side)
    values, unreliable = {}, {}
    for s in sides:
        suffix = "" if len(sides) == 1 else ("_l" if s == "left" else "_r")
        far = s != proc.side
        for a in preset.angles:
            idx = [resolve_point(p, s) for p in a.points]
            xy = [proc.points[:, i, :2].astype(float) for i in idx]
            if a.type == "joint":
                v = joint_angle(*xy, clinical=a.clinical, internal=internal)
            elif a.type == "lines":
                v = lines_angle(*xy, clinical=a.clinical, internal=internal)
            elif a.ref == "vertical":
                v = segment_vertical(*xy, f)
            else:
                v = segment_horizontal(*xy, f)
            bad = proc.unreliable[:, idx].any(axis=1) | np.isnan(v)
            if far:
                bad = np.ones_like(bad)
            values[a.id + suffix] = v
            unreliable[a.id + suffix] = bad
    return AngleResult(values, unreliable, f, sides, internal)
