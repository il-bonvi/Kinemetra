"""Scheletro canonico: nomi, indici, connessioni e mappatura dai modelli."""

from __future__ import annotations

import numpy as np

# Punti misurati dal modello, poi punti derivati (centro anche, collo).
MEASURED = [
    "nose",
    "l_shoulder", "r_shoulder", "l_elbow", "r_elbow", "l_wrist", "r_wrist",
    "l_hip", "r_hip", "l_knee", "r_knee", "l_ankle", "r_ankle",
    "l_heel", "r_heel", "l_toe", "r_toe",
]
DERIVED = ["hip_center", "neck"]
NAMES = MEASURED + DERIVED
INDEX = {n: i for i, n in enumerate(NAMES)}
N_POINTS = len(NAMES)

# Coppie per disegnare lo scheletro; il lato (l_/r_) decide il colore.
BONES = [
    ("neck", "nose"),
    ("l_shoulder", "r_shoulder"), ("l_hip", "r_hip"),
    ("l_shoulder", "l_elbow"), ("l_elbow", "l_wrist"),
    ("r_shoulder", "r_elbow"), ("r_elbow", "r_wrist"),
    ("l_shoulder", "l_hip"), ("r_shoulder", "r_hip"),
    ("l_hip", "l_knee"), ("l_knee", "l_ankle"), ("l_ankle", "l_heel"),
    ("l_ankle", "l_toe"), ("l_heel", "l_toe"),
    ("r_hip", "r_knee"), ("r_knee", "r_ankle"), ("r_ankle", "r_heel"),
    ("r_ankle", "r_toe"), ("r_heel", "r_toe"),
]

# Halpe26 (RTMPose body7-halpe26): 0 nose, 1-2 occhi, 3-4 orecchie, 5/6 spalle sx/dx,
# 7/8 gomiti, 9/10 polsi, 11/12 anche, 13/14 ginocchia, 15/16 caviglie, 17 testa,
# 18 collo, 19 centro anche, 20/21 alluce, 22/23 mignolo, 24/25 tallone (sx/dx).
HALPE26 = {
    "nose": 0, "l_shoulder": 5, "r_shoulder": 6, "l_elbow": 7, "r_elbow": 8,
    "l_wrist": 9, "r_wrist": 10, "l_hip": 11, "r_hip": 12, "l_knee": 13, "r_knee": 14,
    "l_ankle": 15, "r_ankle": 16, "l_heel": 24, "r_heel": 25, "l_toe": 20, "r_toe": 21,
}


def add_derived(pts: np.ndarray) -> np.ndarray:
    """Completa (N_POINTS, 3) calcolando centro anche e collo (conf = minima delle due)."""
    for name, (a, b) in {"hip_center": ("l_hip", "r_hip"),
                         "neck": ("l_shoulder", "r_shoulder")}.items():
        pa, pb = pts[INDEX[a]], pts[INDEX[b]]
        pts[INDEX[name], :2] = (pa[:2] + pb[:2]) / 2
        pts[INDEX[name], 2] = min(pa[2], pb[2])
    return pts


def from_halpe26(keypoints: np.ndarray, scores: np.ndarray) -> np.ndarray:
    """(26, 2) e (26,) -> (N_POINTS, 3) canonico [x, y, confidenza]."""
    out = np.zeros((N_POINTS, 3), dtype=np.float32)
    for name, src in HALPE26.items():
        out[INDEX[name], :2] = keypoints[src]
        out[INDEX[name], 2] = scores[src]
    return add_derived(out)


def empty_points() -> np.ndarray:
    """Punti non disponibili: NaN con confidenza 0."""
    out = np.full((N_POINTS, 3), np.nan, dtype=np.float32)
    out[:, 2] = 0
    return out
