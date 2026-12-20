"""Una alzata del catalogo: chi, quando, quale alzata, con quale carico (`lift.json` nella sua cartella)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

FILE_NAME = "lift.json"
UNCATEGORIZED = "Uncategorized"        # atleta o alzata non indicati (nome della cartella, in inglese)
LEGACY_UNCATEGORIZED = "Senza categoria"   # dicitura dei cataloghi vecchi: sinonimo, da unire con un'azione esplicita
NO_DATE = "Senza data"                 # nome della cartella quando la data non c'è
FORMAT_VERSION = 1
_BAD = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def clean_name(text: str) -> str:
    """Testo adatto a un nome di cartella (anche su Windows); ValueError se resta vuoto."""
    out = re.sub(r"\s+", " ", _BAD.sub(" ", text)).strip(" .")
    if not out:
        raise ValueError("Nome vuoto o non valido.")
    return out


def is_uncategorized(name: str) -> bool:
    """True per «Uncategorized» e per la vecchia dicitura «Senza categoria» (maiuscole a parte)."""
    return name.casefold() in (UNCATEGORIZED.casefold(), LEGACY_UNCATEGORIZED.casefold())


def load_text(load_kg: float | None) -> str:
    """100.0 -> «100», 102.5 -> «102.5»; vuoto se il carico non c'è."""
    return "" if load_kg is None else f"{load_kg:g}"


@dataclass(frozen=True)
class LiftEntry:
    athlete: str
    day: date | None
    lift: str
    load_kg: float | None = None
    video: str = ""                     # nome del file video dentro la cartella
    folder: Path = Path()               # non salvato: dov'è l'alzata

    @property
    def video_path(self) -> Path:
        return self.folder / self.video

    @property
    def day_text(self) -> str:
        return self.day.isoformat() if self.day else NO_DATE

    def label(self) -> str:
        load = f" · {load_text(self.load_kg)} kg" if self.load_kg is not None else ""
        return f"{self.day_text} · {self.lift}{load}"

    def with_changes(self, **kw) -> "LiftEntry":
        return replace(self, **kw)

    def to_dict(self) -> dict:
        return {"format_version": FORMAT_VERSION, "athlete": self.athlete, "date": self.day.isoformat() if self.day else None,
                "lift": self.lift, "load_kg": self.load_kg, "video": self.video}

    @staticmethod
    def from_dict(d: dict, folder: Path) -> "LiftEntry":
        if d.get("format_version") != FORMAT_VERSION:
            raise ValueError(f"Versione non supportata: {d.get('format_version')}")
        load = d.get("load_kg")
        return LiftEntry(clean_name(str(d["athlete"])), date.fromisoformat(d["date"]) if d.get("date") else None,
                         clean_name(str(d["lift"])), None if load is None else float(load),
                         str(d.get("video", "")), folder)


def write_entry(entry: LiftEntry) -> None:
    (entry.folder / FILE_NAME).write_text(json.dumps(entry.to_dict(), ensure_ascii=False, indent=1),
                                          encoding="utf-8")


def read_entry(folder: Path) -> LiftEntry:
    """ValueError se `lift.json` manca o non è valido."""
    try:
        return LiftEntry.from_dict(json.loads((folder / FILE_NAME).read_text(encoding="utf-8")), folder)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"{folder.name}: {exc}") from exc
