"""Geometria 2D degli angoli, nel piano dell'immagine (asse y verso il basso).

Convenzioni (tutti gli angoli sono 2D, non 3D):
- Giunto A-B-C: angolo interno theta in [0, 180] tra BA e BC. Clinico (default):
  `flexion` = 180 - theta (0 = estensione completa: ginocchio, anca, gomito);
  `dorsiflexion` = 90 - theta (caviglia: 0 = tibia perpendicolare al piede,
  positivo in dorsiflessione); `raw` = theta (es. spalla: 0 = braccio lungo il busto).
- Due rette (`lines`): angolo interno tra il vettore p0->p1 e il vettore p2->p3, poi stesse
  conversioni cliniche. Caviglia: p0->p1 = caviglia->ginocchio (tibia), p2->p3 = tallone->punta
  (asse del piede): 0 = tibia perpendicolare al piede, positivo in dorsiflessione.
- Segmento rispetto alla verticale: angolo in (-180, 180] del vettore p->q dalla verticale
  verso l'alto, positivo verso la direzione in cui e' rivolto l'atleta. 0 = verticale su,
  90 = orizzontale in avanti, oltre 90 = punta q sotto p (es. spalle sotto le anche).
  Continuo attraverso l'orizzontale. Se il vettore punta chiaramente in basso (oltre 120 gradi,
  es. ginocchio->caviglia) viene invertito, cosi' l'ordine dei punti non conta per la tibia.
- Segmento rispetto all'orizzontale: angolo del vettore p->q dall'orizzontale verso la
  direzione dell'atleta, positivo se q sta piu' in basso. Coscia anca->ginocchio: 90 = in piedi,
  0 = parallela, negativo = sotto il parallelo. Continuo attraverso la verticale.
`facing` e' +1 (atleta rivolto a destra nell'immagine) o -1 (a sinistra).
"""

from __future__ import annotations

import numpy as np

CLINICAL = ("flexion", "dorsiflexion", "raw")


def joint_interior(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Angolo interno in gradi in B, per array (n, 2)."""
    u, v = a - b, c - b
    cross = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    dot = (u * v).sum(axis=1)
    return np.degrees(np.arctan2(np.abs(cross), dot))


def joint_signed(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Angolo interno continuo nel tempo, non limitato a 180: oltre l'estensione (es. 185) non si ribalta.

    Si parte dall'angolo con segno in B (da BA a BC), si "srotola" nel tempo (niente salto di 360 gradi
    quando passa per 180) e si sceglie il verso in cui il giunto e' piegato per piu' tempo: li' l'angolo
    e' minore di 180, e l'iperestensione viene oltre 180. Serve la serie intera (n, 2) di frame."""
    u, v = a - b, c - b
    phi = np.degrees(np.arctan2(u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0], (u * v).sum(axis=1)))
    out = np.full(len(phi), np.nan)
    ok = np.isfinite(phi)
    if not ok.any():
        return out
    idx = np.flatnonzero(ok)
    runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)             # tratti senza buchi
    unwrapped = [np.degrees(np.unwrap(np.radians(phi[r]))) for r in runs]
    base = np.concatenate([phi[r] for r in runs])
    clear = base[np.abs(base) < 160]                                        # chiaramente piegato
    sign = np.sign(np.median(clear)) if len(clear) else np.sign(np.mean(base))
    sign = 1.0 if sign == 0 else sign
    for r, un in zip(runs, unwrapped):
        theta = sign * un
        med = np.median(theta)
        out[r] = theta + 360.0 * np.round((180.0 - med) / 360.0)            # mediana tra 0 e 360
    return out


def joint_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray, clinical: str = "flexion",
                internal: bool = False, signed: bool = False) -> np.ndarray:
    theta = joint_signed(a, b, c) if signed else joint_interior(a, b, c)
    return _clinical(theta, clinical, internal)


def _clinical(theta: np.ndarray, clinical: str, internal: bool) -> np.ndarray:
    if internal or clinical == "raw":
        return theta
    if clinical == "flexion":
        return 180.0 - theta
    if clinical == "dorsiflexion":
        return 90.0 - theta
    raise ValueError(f"Convenzione clinica sconosciuta: {clinical}")


def lines_angle(p0: np.ndarray, p1: np.ndarray, p2: np.ndarray, p3: np.ndarray,
                clinical: str = "dorsiflexion", internal: bool = False) -> np.ndarray:
    """Angolo tra i vettori p0->p1 e p2->p3 (per array (n, 2)), con le conversioni dei giunti."""
    u, v = p1 - p0, p3 - p2
    cross = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    theta = np.degrees(np.arctan2(np.abs(cross), (u * v).sum(axis=1)))
    return _clinical(theta, clinical, internal)


def _flip_if_beyond(angle: np.ndarray, limit: float) -> np.ndarray:
    """Inverte il vettore (angolo +-180) dove l'angolo supera `limit` in valore assoluto."""
    return np.where(np.abs(angle) > limit, angle - np.sign(angle) * 180.0, angle)


def segment_vertical(p: np.ndarray, q: np.ndarray, facing: int) -> np.ndarray:
    d = q - p
    a = np.degrees(np.arctan2(facing * d[:, 0], -d[:, 1]))
    return _flip_if_beyond(a, 120.0)


def segment_horizontal(p: np.ndarray, q: np.ndarray, facing: int) -> np.ndarray:
    d = q - p
    a = np.degrees(np.arctan2(d[:, 1], facing * d[:, 0]))
    return _flip_if_beyond(a, 135.0)
