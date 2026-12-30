"""Elenco dei tagli (intervalli di frame) da esportare. Nessuna dipendenza da Qt."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Segment:
    start: int  # frame iniziale, incluso
    end: int  # frame finale, incluso
    output: Path | None = None  # clip salvato, se gia' esportato

    @property
    def n_frames(self) -> int:
        return self.end - self.start + 1


class SegmentList:
    """Tagli ordinati per inizio; due tagli identici non sono ammessi."""

    def __init__(self) -> None:
        self._items: list[Segment] = []
        self.discarded: set[Path] = set()  # clip salvati di tagli poi cambiati o tolti

    def __len__(self) -> int:
        return len(self._items)

    def __getitem__(self, i: int) -> Segment:
        return self._items[i]

    def __iter__(self) -> Iterator[Segment]:
        return iter(self._items)

    def add(self, start: int, end: int) -> int:
        """Aggiunge il taglio e ne restituisce la posizione nell'elenco."""
        if start < 0 or end < start:
            raise ValueError(f"Taglio non valido: {start}-{end}.")
        if any(s.start == start and s.end == end for s in self._items):
            raise ValueError("Questo taglio e' gia' in elenco.")
        seg = Segment(start, end)
        self._items.append(seg)
        self._items.sort(key=lambda s: (s.start, s.end))
        return self._items.index(seg)

    def remove(self, i: int) -> None:
        self._discard(self._items[i])
        del self._items[i]

    def clear(self) -> None:
        self._items.clear()
        self.discarded.clear()

    def set(self, i: int, start: int, end: int) -> int:
        """Sposta gli estremi del taglio `i` (andra' riesportato) e ne restituisce la nuova posizione."""
        if start < 0 or end < start:
            raise ValueError(f"Taglio non valido: {start}-{end}.")
        seg = self._items[i]
        if (seg.start, seg.end) != (start, end):
            self._discard(seg)
            seg.start, seg.end, seg.output = start, end, None
            self._items.sort(key=lambda s: (s.start, s.end))
        return next(k for k, s in enumerate(self._items) if s is seg)

    def gap(self, frame: int, n_frames: int, skip: int | None = None) -> tuple[int, int] | None:
        """Tratto libero che contiene `frame` (estremi inclusi), o None se li' c'e' un taglio."""
        lo, hi = 0, n_frames - 1
        for i, s in enumerate(self._items):
            if i == skip:
                continue
            if s.start <= frame <= s.end:
                return None
            if s.end < frame:
                lo = max(lo, s.end + 1)
            else:
                hi = min(hi, s.start - 1)
        return lo, hi

    def _discard(self, seg: Segment) -> None:
        if seg.output:
            self.discarded.add(seg.output)

    def pending(self) -> list[Segment]:
        """Tagli non ancora esportati."""
        return [s for s in self._items if s.output is None]
