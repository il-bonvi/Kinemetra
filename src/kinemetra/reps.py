"""Ripetizioni di un video (intervalli di frame), salvate accanto al video. Senza interfaccia."""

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

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, i: int) -> Rep:
        return self._items[i]

    def __iter__(self) -> Iterator[Rep]:
        return iter(self._items)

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

    def target(self, frame: int, edge: str) -> int | None:
        """La rep a cui si applica «inizio qui» / «fine qui»: quella in cui si e', altrimenti
        la successiva (per l'inizio) o la precedente (per la fine)."""
        if edge == "start":
            return next((i for i, r in enumerate(self._items) if r.end > frame), None)
        return next((i for i in range(len(self._items) - 1, -1, -1) if self._items[i].start < frame), None)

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
    data = {"version": VERSION, "reps": [[r.start, r.end] for r in reps]}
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
    except (KeyError, TypeError, ValueError, OSError) as exc:
        raise ValueError(f"{path.name} non leggibile: {exc}") from exc
    return out
