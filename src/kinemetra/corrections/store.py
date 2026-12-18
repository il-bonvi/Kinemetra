"""Correzioni manuali dei punti: cosa è stato spostato, cosa è stato rivisto, annulla/ripeti.

Il risultato del modello non si tocca mai: le correzioni stanno a parte e si applicano sopra
(`apply`). «Ripristina» toglie la correzione e torna a vedere il valore del modello.

Stato di un frame:
- `auto`       nessuna correzione e non rivisto (punti del modello, mai guardati)
- `corrected`  ci sono punti spostati, ma il frame non è ancora confermato
- `confirmed`  l'hai rivisto per intero (con o senza correzioni): solo questi servono per addestrare

Ogni punto corretto ha dei segni: `occluded` (nascosto, posizionato a stima: nell'addestramento
vale «non visibile») e `interpolated` (calcolato tra due frame corretti, non posizionato a mano).
Le interpolazioni non contano nelle variazioni rispetto al modello.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

import numpy as np

from kinemetra.pose.skeleton import INDEX, MEASURED, add_derived

AUTO, CORRECTED, CONFIRMED = "auto", "corrected", "confirmed"
OCCLUDED, INTERPOLATED = 1, 2   # segni di un punto corretto (bit)
Record = dict  # {"reviewed": bool, "points": {nome: [x, y, x_originale, y_originale, segni]}}


@dataclass(frozen=True)
class Variation:
    """Quanto un punto è stato spostato rispetto al modello (pixel del video)."""

    frame: int
    point: str
    dx: float
    dy: float

    @property
    def distance(self) -> float:
        return float(np.hypot(self.dx, self.dy))


@dataclass(frozen=True)
class _Edit:
    frame: int
    before: Record | None
    after: Record | None
    group: int = 0          # modifiche dello stesso gruppo si annullano insieme (es. interpolazione)


class Corrections:
    def __init__(self, model: str = "") -> None:
        self.model = model          # modello che ha prodotto i punti originali
        self._frames: dict[int, Record] = {}
        self._undo: list[_Edit] = []
        self._redo: list[_Edit] = []
        self._group = 0

    # --- lettura -----------------------------------------------------------------------
    def status(self, frame: int) -> str:
        rec = self._frames.get(frame)
        if rec is None:
            return AUTO
        if rec["reviewed"]:
            return CONFIRMED
        return CORRECTED if rec["points"] else AUTO

    def frames(self, status: str | None = None) -> list[int]:
        """Frame con qualcosa di registrato, in ordine; con `status` solo quelli di quello stato."""
        return sorted(f for f in self._frames if status in (None, self.status(f)))

    def point(self, frame: int, name: str) -> tuple[float, float] | None:
        """Posizione corretta di un punto, o None se è quella del modello."""
        p = self._frames.get(frame, {}).get("points", {}).get(name)
        return None if p is None else (p[0], p[1])

    def is_occluded(self, frame: int, name: str) -> bool:
        return self._flags(frame, name) & OCCLUDED != 0

    def is_interpolated(self, frame: int, name: str) -> bool:
        return self._flags(frame, name) & INTERPOLATED != 0

    def is_empty(self) -> bool:
        return not self._frames

    # --- modifica ----------------------------------------------------------------------
    def move(self, frame: int, name: str, xy: tuple[float, float],
             original_xy: tuple[float, float], *, occluded: bool | None = None) -> None:
        """Sposta un punto a mano. `original_xy` è dove l'aveva messo il modello (resta quello
        della prima correzione se il punto viene spostato più volte). `occluded`: il punto è
        nascosto e lo metti a stima (None = lascia il segno che aveva)."""
        _check(frame, name)
        x, y = float(xy[0]), float(xy[1])
        if not (np.isfinite(x) and np.isfinite(y)):
            raise ValueError("Posizione non valida.")
        new = self._copy(frame)
        old = new["points"].get(name)
        ox, oy = (old[2], old[3]) if old else (float(original_xy[0]), float(original_xy[1]))
        occ = bool(old[4] & OCCLUDED) if old and occluded is None else bool(occluded)
        new["points"][name] = [x, y, ox, oy, OCCLUDED if occ else 0]     # a mano: non interpolato
        self._set(frame, new)

    def interpolate(self, first: int, last: int, name: str, originals: np.ndarray) -> list[int]:
        """Riempie i frame tra due frame già corretti con una retta (un solo annulla).

        Non tocca i frame dove hai già posizionato il punto a mano. `originals` sono i punti del
        modello (frame, punto, 3), per ricordare l'originale. Restituisce i frame riempiti."""
        _check(first, name)
        if last - first < 2:
            return []
        a, b = self._frames.get(first, {}).get("points", {}).get(name), \
            self._frames.get(last, {}).get("points", {}).get(name)
        if a is None or b is None:
            raise ValueError("Servono due frame già corretti per questo punto.")
        flag = INTERPOLATED | (OCCLUDED if a[4] & b[4] & OCCLUDED else 0)
        self._group += 1
        done = []
        for f in range(first + 1, last):
            cur = self._frames.get(f, {}).get("points", {}).get(name)
            if cur is not None and not cur[4] & INTERPOLATED:
                continue
            t = (f - first) / (last - first)
            x, y = a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])
            ox, oy = (float(v) for v in originals[f, INDEX[name], :2]) if f < len(originals) else (x, y)
            if not (np.isfinite(ox) and np.isfinite(oy)):
                ox, oy = x, y
            new = self._copy(f)
            new["points"][name] = [x, y, ox, oy, flag]
            self._set(f, new, keep_group=True)
            done.append(f)
        return done

    def hold(self, first: int, last: int, name: str, xy: tuple[float, float], originals: np.ndarray,
             *, occluded: bool = False, keep: int | None = None) -> list[int]:
        """Mette il punto nella stessa posizione in tutti i frame da `first` a `last` (compresi),
        anche dove l'avevi già corretto, tranne `keep` (il frame da cui prendi la posizione).
        Un solo annulla. Restituisce i frame riempiti."""
        _check(first, name)
        x, y = float(xy[0]), float(xy[1])
        if first > last or not (np.isfinite(x) and np.isfinite(y)):
            raise ValueError("Intervallo o posizione non validi.")
        self._group += 1
        done = []
        for f in range(first, last + 1):
            if f == keep:
                continue
            ox, oy = (float(v) for v in originals[f, INDEX[name], :2]) if f < len(originals) else (x, y)
            if not (np.isfinite(ox) and np.isfinite(oy)):
                ox, oy = x, y
            old = self._frames.get(f, {}).get("points", {}).get(name)
            if old is not None:
                ox, oy = old[2], old[3]                      # l'originale resta quello del modello
            new = self._copy(f)
            new["points"][name] = [x, y, ox, oy, INTERPOLATED | (OCCLUDED if occluded else 0)]
            self._set(f, new, keep_group=True)
            done.append(f)
        return done

    def restore(self, frame: int, name: str) -> None:
        """Torna al valore del modello per un punto."""
        _check(frame, name)
        new = self._copy(frame)
        if new["points"].pop(name, None) is not None:
            self._set(frame, new)

    def restore_frame(self, frame: int) -> None:
        """Toglie tutte le correzioni del frame e la conferma."""
        if frame in self._frames:
            self._set(frame, None)

    def confirm(self, frame: int, on: bool = True) -> None:
        """Segna il frame come rivisto per intero (o toglie la conferma)."""
        if frame < 0:
            raise ValueError("Frame non valido.")
        new = self._copy(frame)
        if new["reviewed"] != on:
            new["reviewed"] = on
            self._set(frame, new)

    def confirm_range(self, frames: range | list[int]) -> list[int]:
        """Conferma tanti frame insieme (un solo annulla). Un frame senza correzioni confermato
        vuol dire «i punti del modello vanno bene». Restituisce i frame cambiati."""
        self._group += 1
        done = []
        for f in frames:
            if f < 0:
                raise ValueError("Frame non valido.")
            if self._frames.get(f, {}).get("reviewed"):
                continue
            new = self._copy(f)
            new["reviewed"] = True
            self._set(f, new, keep_group=True)
            done.append(f)
        return done

    # --- annulla / ripeti --------------------------------------------------------------
    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> int | None:
        """Annulla l'ultima modifica; restituisce il frame interessato (o None)."""
        return self._step(self._undo, self._redo, use_before=True)

    def redo(self) -> int | None:
        return self._step(self._redo, self._undo, use_before=False)

    # --- uso dei dati ------------------------------------------------------------------
    def apply(self, points: np.ndarray) -> np.ndarray:
        """Copia di `points` (frame, punto, [x, y, conf]) con le correzioni sopra.

        I punti corretti hanno confidenza 1 (li ha guardati una persona); centro anche e collo
        si ricalcolano. I frame fuori dal video si ignorano."""
        out = np.array(points, dtype=np.float32, copy=True)
        for frame, rec in self._frames.items():
            if frame >= len(out) or not rec["points"]:
                continue
            for name, (x, y, *_rest) in rec["points"].items():
                out[frame, INDEX[name]] = (x, y, 1.0)
            add_derived(out[frame])
        return out

    def points_at(self, frame: int) -> dict[str, int]:
        """Punti corretti di un frame con i loro segni (bit OCCLUDED / INTERPOLATED)."""
        return {n: int(p[4]) for n, p in self._frames.get(frame, {}).get("points", {}).items()}

    def stamp(self, points: np.ndarray, unreliable: np.ndarray | None = None) -> None:
        """Mette i punti corretti esattamente dove li hai messi su dei punti già elaborati (dopo
        riempimento e filtro, che altrimenti li sposterebbero un poco). Modifica `points` sul posto;
        i punti corretti non sono più «inaffidabili»; centro anche e collo si ricalcolano."""
        for frame, rec in self._frames.items():
            if frame >= len(points) or not rec["points"]:
                continue
            for name, (x, y, *_rest) in rec["points"].items():
                points[frame, INDEX[name], :2] = (x, y)
                if unreliable is not None:
                    unreliable[frame, INDEX[name]] = False
            add_derived(points[frame])

    def variations(self) -> list[Variation]:
        """Di quanto ogni punto corretto si discosta dal modello."""
        return [Variation(f, n, p[0] - p[2], p[1] - p[3])
                for f in self.frames() for n, p in sorted(self._frames[f]["points"].items())
                if not p[4] & INTERPOLATED]

    def bias_by_point(self) -> dict[str, tuple[int, float, float, float]]:
        """Per punto: (n correzioni, dx medio, dy medio, distanza media). Un dx o dy medio lontano
        da zero indica un errore sistematico del modello, non casuale."""
        groups: dict[str, list[Variation]] = {}
        for v in self.variations():
            groups.setdefault(v.point, []).append(v)
        return {n: (len(vs), float(np.mean([v.dx for v in vs])), float(np.mean([v.dy for v in vs])),
                    float(np.mean([v.distance for v in vs]))) for n, vs in groups.items()}

    # --- salvataggio -------------------------------------------------------------------
    def to_dict(self) -> dict:
        return {"version": 1, "model": self.model, "frames": {
            str(f): {"reviewed": r["reviewed"],
                     "points": {n: [round(v, 2) for v in p[:4]] + [p[4]] for n, p in r["points"].items()}}
            for f, r in sorted(self._frames.items())}}

    @classmethod
    def from_dict(cls, d: dict) -> Corrections:
        if d.get("version") != 1:
            raise ValueError(f"Versione delle correzioni non supportata: {d.get('version')}")
        c = cls(str(d.get("model", "")))
        for f, rec in d.get("frames", {}).items():
            for n in rec["points"]:
                _check(int(f), n)
            c._frames[int(f)] = {"reviewed": bool(rec["reviewed"]), "points": {
                n: [float(v) for v in p[:4]] + [int(p[4]) if len(p) > 4 else 0]
                for n, p in rec["points"].items()}}
        return c

    # --- interno -----------------------------------------------------------------------
    def _copy(self, frame: int) -> Record:
        return copy.deepcopy(self._frames.get(frame, {"reviewed": False, "points": {}}))

    def _flags(self, frame: int, name: str) -> int:
        p = self._frames.get(frame, {}).get("points", {}).get(name)
        return 0 if p is None else int(p[4])

    def _set(self, frame: int, rec: Record | None, keep_group: bool = False) -> None:
        """Registra il cambiamento (per annulla/ripeti). Un frame vuoto e non rivisto sparisce."""
        if rec is not None and not rec["points"] and not rec["reviewed"]:
            rec = None
        if not keep_group:
            self._group += 1
        self._undo.append(_Edit(frame, copy.deepcopy(self._frames.get(frame)), copy.deepcopy(rec),
                                self._group))
        self._redo.clear()
        self._put(frame, rec)

    def _put(self, frame: int, rec: Record | None) -> None:
        if rec is None:
            self._frames.pop(frame, None)
        else:
            self._frames[frame] = rec

    def _step(self, src: list[_Edit], dst: list[_Edit], *, use_before: bool) -> int | None:
        if not src:
            return None
        group, first = src[-1].group, src[-1].frame
        while src and src[-1].group == group:
            e = src.pop()
            self._put(e.frame, copy.deepcopy(e.before if use_before else e.after))
            dst.append(e)
            first = e.frame
        return first


def _check(frame: int, name: str) -> None:
    if frame < 0:
        raise ValueError("Frame non valido.")
    if name not in MEASURED:
        raise ValueError(f"Punto non correggibile: {name} (solo i punti misurati; i derivati si ricalcolano).")
