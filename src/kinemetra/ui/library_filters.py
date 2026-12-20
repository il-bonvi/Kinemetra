"""Filtri e conteggi della Libreria, senza Qt (si provano a parte)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from kinemetra.catalog import UNCATEGORIZED, LiftEntry, is_uncategorized

PERIODS = {"30d": "Ultimi 30 giorni", "year": "Quest'anno"}


def athlete_matches(entry: LiftEntry, athlete: str | None) -> bool:
    """`None` = tutti. «Uncategorized» comprende anche la vecchia dicitura «Senza categoria»."""
    if athlete is None:
        return True
    if is_uncategorized(athlete):
        return is_uncategorized(entry.athlete)
    return entry.athlete.casefold() == athlete.casefold()


def in_period(entry: LiftEntry, period: str | None, today: date | None = None) -> bool:
    if period is None:
        return True
    today = today or date.today()
    if entry.day is None:
        return False
    if period == "30d":
        return today - timedelta(days=30) <= entry.day <= today
    if period == "year":
        return entry.day.year == today.year
    return True


def filter_entries(entries: list[LiftEntry], *, athlete: str | None = None, lift: str | None = None,
                   period: str | None = None, text: str = "", today: date | None = None) -> list[LiftEntry]:
    words = text.casefold().split()
    out = []
    for e in entries:
        if not athlete_matches(e, athlete) or not in_period(e, period, today):
            continue
        if lift is not None and e.lift.casefold() != lift.casefold():
            continue
        hay = f"{e.athlete} {e.lift} {e.day_text} {e.video} {'' if e.load_kg is None else f'{e.load_kg:g}kg'}".casefold()
        if all(w in hay for w in words):
            out.append(e)
    return out


def athlete_counts(entries: list[LiftEntry]) -> dict[str, int]:
    """Video per atleta; «Senza categoria» conta sotto «Uncategorized»."""
    counts: dict[str, int] = {}
    for e in entries:
        name = UNCATEGORIZED if is_uncategorized(e.athlete) else e.athlete
        counts[name] = counts.get(name, 0) + 1
    return counts


def month_key(entry: LiftEntry) -> str:
    return entry.day.strftime("%Y-%m") if entry.day else ""


def status_of(entry: LiftEntry) -> tuple[bool, bool]:
    """(analizzato, corretto): dai file accanto al video (`*.npz` dell'analisi, `*.corr.json` delle correzioni)."""
    folder = Path(entry.folder)
    try:
        names = [p.name for p in folder.iterdir()]
    except OSError:
        return False, False
    return any(n.endswith(".npz") for n in names), any(n.endswith(".corr.json") for n in names)
