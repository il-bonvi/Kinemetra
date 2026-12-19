"""Modifiche su più frame insieme (un solo annulla): interpolazione, stesso punto su un intervallo,
conferma in blocco. Mixin di `Corrections`: usa il suo archivio (`_frames`, `_copy`, `_set`, `_group`)."""

from __future__ import annotations

import numpy as np

from kinemetra.corrections.flags import INTERPOLATED, OCCLUDED, check_point
from kinemetra.pose.skeleton import INDEX


class BulkMixin:
    _frames: dict
    _group: int

    def interpolate(self, first: int, last: int, name: str, originals: np.ndarray) -> list[int]:
        """Riempie i frame tra due frame già corretti con una retta (un solo annulla).

        Non tocca i frame dove hai già posizionato il punto a mano. `originals` sono i punti del
        modello (frame, punto, 3), per ricordare l'originale. Restituisce i frame riempiti."""
        check_point(first, name)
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
        check_point(first, name)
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
