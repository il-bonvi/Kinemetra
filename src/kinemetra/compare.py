"""Confronto di due alzate dello stesso esercizio (senza interfaccia).

Ogni alzata e' un intervallo di frame di un video gia' analizzato, con zero o piu' punti
chiave (frame omologhi: fondo, lockout...). Il confronto porta le due alzate su un asse comune:
- "real": tempo reale in secondi dall'inizio (durate diverse restano diverse);
- "linear": 0-100 % tra inizio e fine;
- "keys": 0-100 % con i punti chiave allineati; ogni fase dura la media delle due alzate.
Gli angoli sono 2D nel piano dell'immagine, come nel resto del programma.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks

from kinemetra import workflow as wf
from kinemetra.angles import Preset

MODES = ("keys", "linear", "real")
N_SAMPLES = 501


@dataclass
class Lift:
    label: str
    fps: float
    values: dict[str, np.ndarray]       # angolo -> serie per frame
    unreliable: dict[str, np.ndarray]
    start: int
    end: int                            # inclusi
    keys: list[int] = field(default_factory=list)  # punti chiave interni, in ordine
    points: np.ndarray | None = None    # (n, P, 2), per lo scheletro
    bad: np.ndarray | None = None       # (n, P)
    side: str = "right"                 # lato vicino alla camera: "left" | "right"
    facing: int = 0                     # +1 rivolto a destra, -1 a sinistra, 0 non noto
    geom: dict = field(default_factory=dict)     # id angolo -> (tipo, punti, arco dall'estensione)
    internal: bool = True               # angoli interni (180 = estensione)
    key_names: list[str] = field(default_factory=list)  # nomi dei punti chiave, stesso ordine di `keys`, se ne hanno

    @property
    def n_frames(self) -> int:
        if self.values:
            return len(next(iter(self.values.values())))
        return 0 if self.points is None else len(self.points)      # solo scheletro

    @property
    def duration(self) -> float:
        return (self.end - self.start) / self.fps

    def anchors(self) -> list[int]:
        return [self.start, *self.keys, self.end]

    def validate(self) -> None:
        if not 0 <= self.start < self.end < self.n_frames:
            raise ValueError(f"{self.label}: intervallo non valido ({self.start}-{self.end}).")
        a = self.anchors()
        if any(x >= y for x, y in zip(a, a[1:])):
            raise ValueError(f"{self.label}: i punti chiave devono stare dentro l'intervallo, in ordine.")


def load_lift(video: str | Path, size: tuple[int, int], preset: Preset, *, label: str,
              side: str | None = None, facing: int | None = None, internal: bool = True,
              cutoff_hz: float = 6.0, filter_on: bool = True) -> Lift:
    """Carica l'analisi di un video e calcola gli angoli del preset."""
    a = wf.load_analysis(video, size, cutoff_hz=cutoff_hz, filter_on=filter_on)
    res = wf.angles_for(a, preset, side=side, facing=facing, internal=internal)
    n = a.n_frames
    return Lift(label, a.meta.fps, res.values, res.unreliable, 0, n - 1, [],
                a.proc.points[:, :, :2].copy(), a.proc.unreliable.copy(), a.proc.side, a.proc.facing, res.anchors, res.internal)


def auto_keyframes(values: np.ndarray, start: int, end: int, *, polarity: str = "min",
                   n: int = 1, min_prominence: float = 0.15) -> list[int]:
    """Gli `n` estremi piu' evidenti di una serie dentro [start, end] (estremi dell'intervallo esclusi).

    polarity: "min" (es. fondo dello squat sull'angolo del ginocchio), "max" o "both".
    min_prominence: quota dell'escursione totale sotto la quale un estremo e' rumore.
    """
    seg = np.asarray(values[start:end + 1], dtype=float)
    ok = np.isfinite(seg)
    if ok.sum() < 3:
        return []
    idx = np.arange(len(seg))
    seg = np.interp(idx, idx[ok], seg[ok])
    rng = float(seg.max() - seg.min())
    if rng <= 0:
        return []
    cands: list[tuple[float, int]] = []
    for sign in {"min": (-1,), "max": (1,), "both": (-1, 1)}[polarity]:
        peaks, props = find_peaks(sign * seg, prominence=min_prominence * rng)
        cands += [(float(p), int(i)) for p, i in zip(props["prominences"], peaks)]
    best = sorted(cands, reverse=True)[:n]
    return sorted(start + i for _, i in best)


def angular_velocity(values: np.ndarray, fps: float) -> np.ndarray:
    """Velocita' angolare in gradi/s (derivata centrale; NaN dove mancano i dati)."""
    return np.gradient(np.asarray(values, dtype=float)) * fps


def _sample(series: np.ndarray, frames: np.ndarray) -> np.ndarray:
    """Valore della serie a frame frazionari; NaN fuori dall'intervallo dei frame."""
    out = np.interp(frames, np.arange(len(series)), series)
    out[(frames < 0) | (frames > len(series) - 1)] = np.nan
    return out


@dataclass
class Aligned:
    mode: str
    x: np.ndarray
    xlabel: str
    keys: list[str]
    a: dict[str, np.ndarray]
    b: dict[str, np.ndarray]
    va: dict[str, np.ndarray]    # velocita' angolare reale (gradi/s)
    vb: dict[str, np.ndarray]
    unreliable_a: dict[str, np.ndarray]
    unreliable_b: dict[str, np.ndarray]
    bounds: list[float]          # posizione sull'asse dei punti chiave (e di inizio e fine)

    def velocity(self, curve: np.ndarray, real: np.ndarray, normalized: bool) -> np.ndarray:
        """Velocita' reale (gradi/s) o normalizzata (gradi per 1 % di alzata, derivata della curva)."""
        return np.gradient(curve, self.x) if normalized and self.mode != "real" else real


def match_keys(a: Lift, b: Lift) -> tuple[Lift, Lift]:
    """Le due alzate coi soli punti chiave che si corrispondono: stesso nome, nello stesso ordine.
    Senza nomi restano come sono (valgono per posizione)."""
    if not (a.key_names or b.key_names):
        return a, b
    ia, ib, after = [], [], 0
    lower = [n.casefold() for n in b.key_names]
    for i, name in enumerate(a.key_names):
        if name.casefold() in lower[after:]:
            j = lower.index(name.casefold(), after)
            ia.append(i)
            ib.append(j)
            after = j + 1
    return tuple(replace(lift, keys=[lift.keys[i] for i in idx], key_names=[lift.key_names[i] for i in idx])
                 for lift, idx in ((a, ia), (b, ib)))


def match_keys_all(lifts: list[Lift]) -> list[Lift]:
    """Come `match_keys`, con piu' alzate: restano i nomi che la prima ha in comune con tutte."""
    ref, others = lifts[0], lifts[1:]
    for other in others:
        ref = match_keys(ref, other)[0]
    return [ref, *(match_keys(ref, other)[1] for other in others)]


def key_reference(*lifts: Lift) -> np.ndarray:
    """Posizione (0-100 %) di inizio, punti chiave e fine: ogni fase dura la media delle alzate."""
    ref = lifts[0]
    for other in lifts[1:]:
        if len(other.keys) != len(ref.keys):
            raise ValueError(f"Numero di punti chiave diverso: {ref.label} {len(ref.keys)}, "
                             f"{other.label} {len(other.keys)}.")
    d = np.mean([np.diff(lift.anchors()) / lift.fps for lift in lifts], axis=0)
    return np.concatenate([[0.0], np.cumsum(d) / d.sum() * 100])


def timing(lifts: list[Lift], mode: str) -> tuple[np.ndarray, list[np.ndarray], list[float], str]:
    """Asse comune e, per ogni sua posizione, il frame (frazionario) di ciascuna alzata."""
    if mode not in MODES:
        raise ValueError(f"Modo di allineamento sconosciuto: {mode}")
    if mode == "real":
        x = np.linspace(0, max(lift.duration for lift in lifts), N_SAMPLES)
        frames = [lift.start + x * lift.fps for lift in lifts]
        for lift, f in zip(lifts, frames):
            f[f > lift.end] = np.nan
        return x, frames, [0.0, *(lift.duration for lift in lifts)], "tempo (s)"
    x = np.linspace(0, 100, N_SAMPLES)
    if mode == "linear":
        ref, anchors = np.array([0.0, 100.0]), [[lift.start, lift.end] for lift in lifts]
    else:
        ref, anchors = key_reference(*lifts), [lift.anchors() for lift in lifts]
    return x, [np.interp(x, ref, a) for a in anchors], [float(v) for v in ref], "alzata (%)"


def align_all(lifts: list[Lift], mode: str = "keys", keys: list[str] | None = None) -> list[Aligned]:
    """Porta le alzate su un asse comune. La prima e' il riferimento (`a`); per ciascuna delle altre
    un `Aligned` con lei in `b`, tutti sullo stesso asse e con gli stessi angoli."""
    if mode not in MODES:
        raise ValueError(f"Modo di allineamento sconosciuto: {mode}")
    for lift in lifts:
        lift.validate()
    common = [k for k in lifts[0].values if all(k in o.values for o in lifts[1:])] if keys is None else keys
    if not common:
        raise ValueError("Le alzate non hanno angoli in comune: usa lo stesso preset.")
    x, frames, bounds, xlabel = timing(lifts, mode)
    sampled = []
    for lift, f in zip(lifts, frames):
        values, vel, unreliable = {}, {}, {}
        for k in common:
            values[k] = _sample(lift.values[k], f)
            vel[k] = _sample(angular_velocity(lift.values[k], lift.fps), f)
            unreliable[k] = _sample(lift.unreliable[k].astype(float), f) > 0
        sampled.append((values, vel, unreliable))
    va, vva, ua = sampled[0]
    return [Aligned(mode, x, xlabel, list(common), va, v, vva, vv, ua, u, bounds) for v, vv, u in sampled[1:]]


def align(a: Lift, b: Lift, mode: str = "keys", keys: list[str] | None = None) -> Aligned:
    """Porta le due alzate su un asse comune."""
    return align_all([a, b], mode, keys)[0]


def difference(al: Aligned, key: str) -> tuple[np.ndarray, np.ndarray, int | None]:
    """B − A di un angolo sull'asse comune, «non affidabile» (A o B) e indice dello scostamento
    piu' grande tra i tratti affidabili (None se non ce ne sono)."""
    diff = al.b[key] - al.a[key]
    unreliable = al.unreliable_a[key] | al.unreliable_b[key]
    size = np.where(unreliable, np.nan, np.abs(diff))
    peak = int(np.nanargmax(size)) if np.isfinite(size).any() else None
    return diff, unreliable, peak


def lift_metrics(lift: Lift) -> dict[str, float]:
    """Durate e, per ogni angolo, minimo, massimo, escursione e velocita' angolare di picco."""
    m = {"Durata (s)": lift.duration}
    names = ["inizio", *lift.key_names, "fine"] if len(lift.key_names) == len(lift.keys) else []
    for i, (p, q) in enumerate(zip(lift.anchors(), lift.anchors()[1:]), 1):
        if lift.keys:                                   # con i nomi le fasi di A e B si riconoscono
            phase = f"{names[i - 1]} → {names[i]}" if names else str(i)
            m[f"Fase {phase} (s)"] = (q - p) / lift.fps
    sl = slice(lift.start, lift.end + 1)
    for k, v in lift.values.items():
        w = np.where(lift.unreliable[k], np.nan, v)[sl]
        if not np.isfinite(w).any():
            continue
        vel = np.abs(angular_velocity(np.where(lift.unreliable[k], np.nan, v), lift.fps)[sl])
        m[f"{k} min (°)"], m[f"{k} max (°)"] = float(np.nanmin(w)), float(np.nanmax(w))
        m[f"{k} escursione (°)"] = m[f"{k} max (°)"] - m[f"{k} min (°)"]
        if np.isfinite(vel).any():
            m[f"{k} velocità di picco (°/s)"] = float(np.nanmax(vel))
    return m


def compare_metrics(a: Lift, b: Lift) -> list[tuple[str, float | None, float | None]]:
    """Righe (nome, A, B) per le metriche presenti in almeno una delle due alzate."""
    ma, mb = lift_metrics(a), lift_metrics(b)
    names = list(dict.fromkeys([*ma, *mb]))
    return [(n, ma.get(n), mb.get(n)) for n in names]


def write_comparison_csv(path: str | Path, al: Aligned, label_a: str = "A", label_b: str = "B") -> Path:
    path = Path(path)
    head = [al.xlabel]
    for k in al.keys:
        head += [f"{k}_{label_a}", f"{k}_{label_b}", f"{k}_diff", f"{k}_vel_{label_a}", f"{k}_vel_{label_b}"]

    def cell(v: float) -> str:
        return "" if not np.isfinite(v) else f"{v:.3f}"

    with path.open("w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(head)
        for i, x in enumerate(al.x):
            row = [cell(x)]
            for k in al.keys:
                row += [cell(al.a[k][i]), cell(al.b[k][i]), cell(al.a[k][i] - al.b[k][i]),
                        cell(al.va[k][i]), cell(al.vb[k][i])]
            wr.writerow(row)
    return path
