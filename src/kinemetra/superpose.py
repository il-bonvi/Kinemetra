"""Scheletri di due alzate portati nello stesso tempo e nello stesso spazio. Senza interfaccia.

Le coordinate sono i pixel del video, con l'origine sulla caviglia del lato vicino all'inizio
dell'alzata (y verso il basso). Di norma nessuna scala: le proporzioni restano quelle riprese; a
richiesta B si ingrandisce in modo uniforme fino alla grandezza di A (`size_ratio`). Se i due atleti
guardano in direzioni opposte, B viene specchiato.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from kinemetra.compare import Lift, key_reference, timing
from kinemetra.pose.skeleton import INDEX
from kinemetra.reps import Rep

ANCHOR_FRAMES = 5       # la caviglia e' la mediana dei primi frame, per non ereditare il tremolio
SEGMENTS = (("ankle", "knee"), ("knee", "hip"), ("hip", "shoulder"))      # tibia, coscia, busto


def rep_lift(lift: Lift, rep: Rep, label: str | None = None) -> Lift:
    """L'alzata ristretta a una ripetizione."""
    return replace(lift, start=rep.start, end=rep.end, keys=[], key_names=[], label=label or lift.label)


def anchor(lift: Lift) -> np.ndarray:
    """(x, y) della caviglia vicina all'inizio; ValueError se in tutta l'alzata non c'e'."""
    if lift.points is None:
        raise ValueError(f"{lift.label}: mancano i punti dello scheletro.")
    i = INDEX[f"{lift.side[0]}_ankle"]
    pts = lift.points[lift.start:lift.end + 1, i]
    ok = np.isfinite(pts).all(axis=1)
    if lift.bad is not None and (ok & ~lift.bad[lift.start:lift.end + 1, i]).any():
        ok &= ~lift.bad[lift.start:lift.end + 1, i]
    if not ok.any():
        raise ValueError(f"{lift.label}: la caviglia non si vede mai in questa alzata.")
    return np.median(pts[ok][:ANCHOR_FRAMES], axis=0)


def body_length(lift: Lift) -> float:
    """Tibia + coscia + busto del lato vicino, in pixel; ValueError se un segmento non si vede mai.

    Di ogni segmento si prende il 90° percentile nell'alzata: fuori dal piano l'immagine lo puo'
    solo accorciare, quindi i valori alti sono i piu' vicini alla lunghezza vera.
    """
    if lift.points is None:
        raise ValueError(f"{lift.label}: mancano i punti dello scheletro.")
    total = 0.0
    for a, b in SEGMENTS:
        i, j = (INDEX[f"{lift.side[0]}_{n}"] for n in (a, b))
        pts = lift.points[lift.start:lift.end + 1]
        length = np.linalg.norm(pts[:, j] - pts[:, i], axis=1)
        ok = np.isfinite(length)
        if lift.bad is not None:
            reliable = ok & ~(lift.bad[lift.start:lift.end + 1, i] | lift.bad[lift.start:lift.end + 1, j])
            ok = reliable if reliable.any() else ok
        if not ok.any():
            raise ValueError(f"{lift.label}: non si puo' misurare la grandezza (segmenti mai visibili).")
        total += float(np.percentile(length[ok], 90))
    return total


def size_ratio(a: Lift, b: Lift) -> float:
    """Fattore uniforme che porta B alla grandezza di A."""
    la, lb = body_length(a), body_length(b)
    if la <= 0 or lb <= 0:
        raise ValueError("Grandezza non misurabile.")
    return la / lb


def sample(lift: Lift, frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Punti (m, P, 2) e «non affidabile» (m, P) a frame frazionari (NaN nel frame = niente)."""
    frames = np.asarray(frames, dtype=float)
    out = np.full((len(frames), *lift.points.shape[1:]), np.nan)
    bad = np.ones((len(frames), lift.points.shape[1]), dtype=bool)
    ok = np.isfinite(frames)
    f = np.clip(frames[ok], 0, len(lift.points) - 1)
    lo = np.floor(f + 1e-9).astype(int)
    w = np.clip(f - lo, 0.0, 1.0)
    w[w < 1e-6] = 0.0
    hi = np.where(w > 0, np.minimum(lo + 1, len(lift.points) - 1), lo)   # frame intero: solo quello
    out[ok] = lift.points[lo] + (lift.points[hi] - lift.points[lo]) * w[:, None, None]
    bad[ok] = False if lift.bad is None else lift.bad[lo] | lift.bad[hi]
    return out, bad


@dataclass
class Superposed:
    x: np.ndarray           # asse comune (% dell'alzata, o secondi in tempo reale)
    xlabel: str
    bounds: list[float]
    frames_a: np.ndarray    # frame (frazionario) di ciascun video per ogni posizione
    frames_b: np.ndarray
    a: np.ndarray           # (m, P, 2) rispetto alla caviglia di partenza
    b: np.ndarray
    bad_a: np.ndarray
    bad_b: np.ndarray
    mirrored: bool          # B specchiato

    def box(self) -> tuple[float, float, float, float]:
        """(x min, x max, y min, y max) di entrambi: la stessa inquadratura per tutta l'alzata."""
        pts = np.concatenate([self.a, self.b]).reshape(-1, 2)
        pts = pts[np.isfinite(pts).all(axis=1)]
        (x0, y0), (x1, y1) = pts.min(axis=0), pts.max(axis=0)
        return float(x0), float(x1), float(y0), float(y1)


def superpose(a: Lift, b: Lift, mode: str = "linear", scale: float = 1.0) -> Superposed:
    """`mode` come in `compare.timing`: "linear" (0-100 %), "keys" o "real"; `scale` ingrandisce B."""
    a.validate()
    b.validate()
    origin_a, origin_b = anchor(a), anchor(b)
    x, fa, fb, bounds, xlabel = timing(a, b, mode)
    pa, bad_a = sample(a, fa)
    pb, bad_b = sample(b, fb)
    pa, pb = pa - origin_a, (pb - origin_b) * scale
    mirrored = a.facing * b.facing < 0
    if mirrored:
        pb[..., 0] *= -1
    return Superposed(x, xlabel, bounds, fa, fb, pa, pb, bad_a, bad_b, mirrored)


# --- riproduzione: una posizione comune 0..1 -----------------------------------------------
def n_steps(a: Lift, b: Lift, mode: str = "linear") -> int:
    """Posizioni della barra comune: un passo vale un frame dell'alzata che ne ha di piu'."""
    if mode == "real":
        return int(round(max(a.duration, b.duration) * max(a.fps, b.fps))) + 1
    return max(a.end - a.start, b.end - b.start) + 1


def frames_at(a: Lift, b: Lift, pos: float, mode: str = "linear") -> tuple[float, float]:
    """Frame (frazionario) di A e di B alla posizione `pos`; in tempo reale chi finisce prima resta fermo."""
    if mode == "real":
        t = pos * max(a.duration, b.duration)
        return min(a.start + t * a.fps, a.end), min(b.start + t * b.fps, b.end)
    if mode == "keys":
        ref = key_reference(a, b)
        return tuple(float(np.interp(pos * 100, ref, lift.anchors())) for lift in (a, b))
    return a.start + pos * (a.end - a.start), b.start + pos * (b.end - b.start)


def position_of(a: Lift, b: Lift, side: int, frame: int, mode: str = "linear") -> float:
    """Posizione 0..1 sull'asse comune del frame di A (`side` 0) o di B (1): l'inverso di `frames_at`."""
    lift = (a, b)[side]
    if mode == "real":
        return (frame - lift.start) / lift.fps / max(a.duration, b.duration)
    if mode == "keys":
        return float(np.interp(frame, lift.anchors(), key_reference(a, b))) / 100
    return (frame - lift.start) / (lift.end - lift.start)


def pose_at(lift: Lift, frame: float, origin: np.ndarray, mirror: bool = False, scale: float = 1.0
            ) -> tuple[np.ndarray, np.ndarray]:
    """Scheletro (P, 2) rispetto a `origin` e punti non affidabili (P,) a un frame frazionario."""
    pts, bad = sample(lift, np.array([frame]))
    xy = (pts[0] - origin) * scale
    if mirror:
        xy[:, 0] *= -1
    return xy, bad[0]


def trail(lift: Lift, joint: str, frame: float, origin: np.ndarray, mirror: bool = False, scale: float = 1.0,
          whole: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """Percorso di un'articolazione del lato vicino, come in `pose_at`: (m, 2) e «non affidabile» (m,).

    Dall'inizio dell'alzata fino a `frame` (anche frazionario); con `whole` fino alla fine.
    """
    last = lift.end if whole else min(max(frame, lift.start), lift.end)
    frames = np.arange(lift.start, int(np.floor(last + 1e-9)) + 1, dtype=float)
    if last - frames[-1] > 1e-6:
        frames = np.append(frames, last)
    pts, bad = sample(lift, frames)
    i = INDEX[f"{lift.side[0]}_{joint}"]
    xy = (pts[:, i] - origin) * scale
    if mirror:
        xy[:, 0] *= -1
    return xy, bad[:, i]
