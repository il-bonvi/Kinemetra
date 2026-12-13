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
        del self._items[i]

    def clear(self) -> None:
        self._items.clear()

    def pending(self) -> list[Segment]:
        """Tagli non ancora esportati."""
        return [s for s in self._items if s.output is None]
