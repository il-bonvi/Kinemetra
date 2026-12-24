"""Nome di un punto chiave: si sceglie tra quelli gia' usati (in qualunque video) o se ne scrive uno nuovo."""

from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QInputDialog, QWidget

USUAL = ("fondo", "lockout")


def _settings() -> QSettings:
    return QSettings("Kinemetra", "Kinemetra")


def known_names() -> list[str]:
    saved = [n for n in str(_settings().value("keys/names", "")).split("\n") if n]
    return saved + [n for n in USUAL if n not in saved]


def remember(name: str) -> None:
    saved = [n for n in str(_settings().value("keys/names", "")).split("\n") if n]
    if name not in saved:
        _settings().setValue("keys/names", "\n".join([*saved, name]))


def suggest(used_here: list[str]) -> str:
    """Il primo nome conosciuto che in questa rep manca ancora."""
    taken = {n.casefold() for n in used_here}
    names = known_names()
    return next((n for n in names if n.casefold() not in taken), names[0])


def ask_name(parent: QWidget, current: str) -> str | None:
    """None se si annulla."""
    names = known_names()
    if current not in names:
        names.insert(0, current)
    text, ok = QInputDialog.getItem(parent, "Punto chiave", "Nome (uguale nelle rep da affiancare):",
                                    names, names.index(current), True)
    text = " ".join(text.split())
    if not ok or not text:
        return None
    remember(text)
    return text
