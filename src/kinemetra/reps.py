"""Ripetizioni (intervalli di frame) e punti chiave di un video, salvati accanto al video. Senza interfaccia."""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

VERSION = 1


def reps_path(video: str | Path) -> Path:
    """`x.kinemetra.mp4` -> `x.kinemetra.reps.json`."""
    return Path(video).with_suffix(".reps.json")


@dataclass(frozen=True, order=True)
class Rep:
    start: int  # frame iniziale, incluso
    end: int    # frame finale, incluso


class RepList:
    """Ripetizioni in ordine di tempo: non si sovrappongono (al piu' condividono il frame di confine)."""

    def __init__(self) -> None:
        self._items: list[Rep] = []
        self.names: dict[int, str] = {}     # punti chiave: frame del video -> nome ("fondo", "lockout"...)

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, i: int) -> Rep:
        return self._items[i]

    def __iter__(self) -> Iterator[Rep]:
        return iter(self._items)

    def snapshot(self) -> tuple[tuple[Rep, ...], dict[int, str]]:
        """Stato completo, per annullare."""
        return tuple(self._items), dict(self.names)

    def restore(self, state: tuple[tuple[Rep, ...], dict[int, str]]) -> None:
        self._items, self.names = list(state[0]), dict(state[1])

    def add(self, start: int, end: int) -> int:
        """Aggiunge la ripetizione e ne restituisce la posizione (da 0)."""
        if start < 0 or end <= start:
            raise ValueError("La ripetizione deve finire dopo il suo inizio.")
        for i, r in enumerate(self._items):
            if start < r.end and end > r.start:
                raise ValueError(f"Si sovrappone alla rep {i + 1} (frame {r.start + 1}-{r.end + 1}).")
        rep = Rep(start, end)
        self._items.append(rep)
        self._items.sort()
        return self._items.index(rep)

    def move(self, i: int, edge: str, frame: int, n_frames: int) -> int:
        """Sposta inizio (`"start"`) o fine (`"end"`) della rep, fermandosi alle vicine.
        Restituisce il frame effettivo."""
        r = self._items[i]
        if edge == "start":
            low = self._items[i - 1].end if i > 0 else 0
            frame = max(low, min(frame, r.end - 1))
            self._items[i] = Rep(frame, r.end)
        else:
            high = self._items[i + 1].start if i + 1 < len(self._items) else n_frames - 1
            frame = min(high, max(frame, r.start + 1))
            self._items[i] = Rep(r.start, frame)
        return frame

    @property
    def keys(self) -> list[int]:
        return sorted(self.names)

    def add_key(self, frame: int, name: str) -> None:
        """Mette (o rinomina) il punto chiave sul frame. Nella stessa rep un nome vale una volta sola:
        se c'era gia' altrove, si sposta qui."""
        i = self.at(frame)
        if i is not None or not self._items:
            start, end = (self._items[i].start, self._items[i].end) if i is not None else (0, float("inf"))
            for k in [k for k, n in self.names.items() if start <= k <= end and n.casefold() == name.casefold()]:
                del self.names[k]
        self.names[frame] = name

    def remove_key(self, frame: int) -> str | None:
        return self.names.pop(frame, None)

    def move_key(self, i: int, frame: int, n_frames: int) -> int:
        """Sposta il punto chiave `i` senza scavalcare i vicini. Restituisce il frame effettivo."""
        keys = self.keys
        low = keys[i - 1] + 1 if i > 0 else 0
        high = keys[i + 1] - 1 if i + 1 < len(keys) else n_frames - 1
        frame = max(low, min(frame, high))
        self.names[frame] = self.names.pop(keys[i])
        return frame

    def keys_in(self, start: int, end: int) -> list[int]:
        """Punti chiave interni all'intervallo (estremi esclusi)."""
        return [k for k in self.keys if start < k < end]

    def remove(self, i: int) -> Rep:
        return self._items.pop(i)

    def at(self, frame: int) -> int | None:
        """Ripetizione che contiene il frame; sul confine condiviso vale quella che inizia."""
        for i in range(len(self._items) - 1, -1, -1):
            if self._items[i].start <= frame <= self._items[i].end:
                return i
        return None

    def neighbor(self, frame: int, delta: int) -> int | None:
        """La ripetizione precedente (delta < 0) o successiva rispetto al frame; None se non c'e'."""
        i = self.at(frame)
        if i is not None:
            j = i + (1 if delta > 0 else -1)
            return j if 0 <= j < len(self._items) else None
        if delta > 0:
            return next((k for k, r in enumerate(self._items) if r.start > frame), None)
        return next((k for k in range(len(self._items) - 1, -1, -1) if self._items[k].end < frame), None)


def save_reps(video: str | Path, reps: RepList) -> Path:
    path = reps_path(video)
    data = {"version": VERSION, "reps": [[r.start, r.end] for r in reps], "keys": [[k, reps.names[k]] for k in reps.keys]}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(path)
    return path


def load_reps(video: str | Path, n_frames: int | None = None) -> RepList:
    """Elenco salvato (vuoto se non c'e'). ValueError se il file non e' leggibile."""
    out, path = RepList(), reps_path(video)
    if not path.is_file():
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["version"] != VERSION:
            raise ValueError(f"versione {data['version']}")
        for start, end in data["reps"]:
            if n_frames is None or end < n_frames:
                out.add(int(start), int(end))
        for item in data.get("keys", []):
            frame, name = item if isinstance(item, list) else (item, "chiave")
            if int(frame) >= 0 and (n_frames is None or int(frame) < n_frames):
                out.names[int(frame)] = str(name)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise ValueError(f"{path.name} non leggibile: {exc}") from exc
    return out
