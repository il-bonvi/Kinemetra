"""Elaborazione dei punti grezzi: buchi, filtro, lato vicino, direzione."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from kinemetra.pose.skeleton import INDEX, MEASURED, add_derived
from kinemetra.processing.filters import lowpass_zero_phase
from kinemetra.processing.gaps import fill_gaps, invalid_mask
from kinemetra.processing.sides import facing, near_side

DEFAULT_CUTOFF_HZ = 6.0   # da tarare sui video reali (M2); piu' alto per le olimpiche
DEFAULT_CONF_THR = 0.3
DEFAULT_MAX_GAP_S = 0.2


@dataclass
class Processed:
    points: np.ndarray    # (n, p, 3) riempiti e filtrati (x, y, conf originale)
    raw: np.ndarray       # (n, p, 3) come misurati
    unreliable: np.ndarray  # (n, p) True dove il punto resta non affidabile
    filled: np.ndarray    # (n, p) True dove il punto e' stato interpolato
    side: str             # "left" | "right": lato vicino alla camera
    facing: int           # +1 destra, -1 sinistra, 0 non noto (nell'immagine)


def process(raw: np.ndarray, fps: float, *, cutoff_hz: float = DEFAULT_CUTOFF_HZ,
            conf_thr: float = DEFAULT_CONF_THR, max_gap_s: float = DEFAULT_MAX_GAP_S,
            filter_on: bool = True, frame_size: tuple[int, int] | None = None,
            border_px: float = 2.0, track=None) -> Processed:
    """`frame_size` (larghezza, altezza): i punti fuori dall'inquadratura o sul bordo (entro
    `border_px`) sono non affidabili, anche con confidenza alta (atleta che esce dal campo).
    `track` (kinemetra.tracking.Track): i frame in cui l'atleta non e' stato rilevato (riquadro
    stimato) e quelli in cui il riquadro tocca il bordo (persona tagliata dall'inquadratura)
    hanno tutti i punti non affidabili.
    I punti derivati (centro anche, collo) sono ricalcolati dopo riempimento e filtro."""
    raw = np.asarray(raw, dtype=np.float32)
    measured = [INDEX[n] for n in MEASURED]
    pts = raw.copy()
    bad = invalid_mask(raw[:, measured], conf_thr)
    if frame_size is not None:
        w, h = frame_size
        xy = raw[:, measured, :2]
        with np.errstate(invalid="ignore"):
            bad |= ((xy[..., 0] < border_px) | (xy[..., 0] > w - border_px)
                    | (xy[..., 1] < border_px) | (xy[..., 1] > h - border_px))
    if track is not None and len(track.status) == len(raw):
        bad |= (track.status != 1)[:, None]
        if frame_size is not None:
            w, h = frame_size
            b = track.boxes
            with np.errstate(invalid="ignore"):
                cut = ((b[:, 0] <= border_px) | (b[:, 1] <= border_px)
                       | (b[:, 2] >= w - border_px) | (b[:, 3] >= h - border_px))
            bad |= cut[:, None]
    filled_pts, still_bad = fill_gaps(raw[:, measured], bad, max(1, round(max_gap_s * fps)))
    filled = bad & ~still_bad
    if filter_on:
        filled_pts = lowpass_zero_phase(filled_pts, ~still_bad, fps, cutoff_hz)
    pts[:, measured] = filled_pts
    for i in range(len(pts)):
        if not np.isnan(pts[i, measured, 0]).any():
            add_derived(pts[i])
    unreliable = np.zeros(raw.shape[:2], dtype=bool)
    unreliable[:, measured] = still_bad
    filled_full = np.zeros_like(unreliable)
    filled_full[:, measured] = filled
    for name, (a, b) in {"hip_center": ("l_hip", "r_hip"), "neck": ("l_shoulder", "r_shoulder")}.items():
        unreliable[:, INDEX[name]] = unreliable[:, INDEX[a]] | unreliable[:, INDEX[b]]
        filled_full[:, INDEX[name]] = filled_full[:, INDEX[a]] | filled_full[:, INDEX[b]]
    side = near_side(raw)
    return Processed(pts, raw, unreliable, filled_full, side, facing(pts, side, conf_thr))
