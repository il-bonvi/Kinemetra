"""Dove dovrebbe stare una cartella di alzata, e cosa dice il suo percorso.

`lift.json` è la verità sui dati; il percorso `Atleta/AAAA-MM-GG|Senza data/alzata[_Nkg][_n]` è una comodità.
Qui si confrontano i due, senza mai spostare niente da soli."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from kinemetra.catalog.entry import NO_DATE, LiftEntry, load_text

_LIFT_PART = re.compile(r"^(?P<lift>.+?)(?:_(?P<load>\d+(?:\.\d+)?)kg)?(?:_(?P<n>\d+))?$")


def folder_base(e: LiftEntry) -> str:
    """Nome della cartella senza il numero di disambiguazione: `squat_100kg`."""
    return e.lift + (f"_{load_text(e.load_kg)}kg" if e.load_kg is not None else "")


def is_misplaced(root: Path, e: LiftEntry) -> bool:
    """True se la cartella non sta dove i dati di `lift.json` dicono (maiuscole a parte)."""
    want = (root / e.athlete / e.day_text).parts
    have = e.folder.parent.parts
    if [p.casefold() for p in want] != [p.casefold() for p in have]:
        return True
    base = folder_base(e).casefold()
    name = e.folder.name.casefold()
    return not (name == base or re.fullmatch(re.escape(base) + r"_\d+", name))


def data_from_path(root: Path, folder: Path) -> dict | None:
    """Atleta, data, alzata e carico letti dal percorso, se è del tipo standard (tre livelli sotto la radice)."""
    try:
        parts = folder.relative_to(root).parts
    except ValueError:
        return None
    if len(parts) != 3:
        return None
    athlete, day_text, lift_text = parts
    try:
        day = None if day_text == NO_DATE else date.fromisoformat(day_text)
    except ValueError:
        return None
    m = _LIFT_PART.match(lift_text)
    if not m:
        return None
    load = m.group("load")
    return {"athlete": athlete, "day": day, "lift": m.group("lift"), "load_kg": None if load is None else float(load)}
