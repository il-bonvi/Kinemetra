"""Velocita' di riproduzione e di esportazione: stessa lista in app e nel video annotato."""

from __future__ import annotations

DEFAULT = [0.05, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 1.0, 1.05, 1.15, 1.25, 1.5, 2.0]
MIN, MAX = 0.05, 2.0


def parse(text: str) -> float | None:
    """«0,35», «0.35x», «35%» -> 0.35; None se non e' un numero nei limiti."""
    t = text.strip().lower().replace(",", ".").rstrip("x").strip()
    pct = t.endswith("%")
    try:
        v = float(t.rstrip("%")) / (100 if pct else 1)
    except ValueError:
        return None
    return round(v, 3) if MIN <= v <= MAX else None


def fmt(v: float) -> str:
    return f"{v:g}".replace(".", ",") + "x"


def merged(values: list[float], extra: float | None = None) -> list[float]:
    """Lista ordinata e senza doppioni (con `extra` aggiunto)."""
    return sorted({round(v, 3) for v in [*values, *([] if extra is None else [extra])]})


def load() -> list[float]:
    """Predefinite piu' quelle aggiunte dall'utente (salvate nelle impostazioni)."""
    from PySide6.QtCore import QSettings

    saved = QSettings("Kinemetra", "Kinemetra").value("speeds", "")
    mine = [v for v in (parse(s) for s in str(saved).split(";")) if v is not None]
    return merged(DEFAULT, None) if not mine else merged([*DEFAULT, *mine])


def save_custom(values: list[float]) -> None:
    from PySide6.QtCore import QSettings

    extra = [v for v in values if v not in DEFAULT]
    QSettings("Kinemetra", "Kinemetra").setValue("speeds", ";".join(f"{v:g}" for v in extra))
