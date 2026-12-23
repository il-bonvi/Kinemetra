"""Punti chiave nel Confronto: ricerca automatica da un angolo e salvataggio accanto ai video."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.compare import Lift, auto_keyframes
from kinemetra.reps import load_reps, save_reps

EXTREMES = (("min", "Minimo"), ("max", "Massimo"))


def keys_note(a: Lift, b: Lift) -> str:
    """Perche' non si puo' allineare per punti chiave ("" se si puo')."""
    if len(a.keys) != len(b.keys):
        return f"Punti chiave diversi (A {len(a.keys)}, B {len(b.keys)}): allineo su inizio e fine."
    return "" if a.keys else "Nessun punto chiave (F nel video, o «Trova punti chiave»): allineo su inizio e fine."


def find_keys(targets: list[tuple[Path, Lift]], angle: str, polarity: str) -> tuple[dict, int]:
    """Un punto chiave per alzata, all'estremo di `angle`, al posto di quelli che aveva.

    Restituisce ({video: tutti i suoi punti chiave}, quante alzate senza un estremo evidente).
    """
    saved, missing = {}, 0
    for video, lift in targets:
        found = auto_keyframes(lift.values[angle], lift.start, lift.end, polarity=polarity, n=1)
        if not found:                       # niente estremo: quelli segnati a mano restano
            missing += 1
            continue
        reps = load_reps(video)
        reps.set_keys_in(lift.start, lift.end, found)
        save_reps(video, reps)
        saved[video] = reps.keys
    return saved, missing


def keys_menu(angles: list[str], pick: Callable[[str, str], None], parent: QWidget | None = None) -> QMenu:
    menu = QMenu(parent)
    menu.addAction("Sostituisce quelli delle rep mostrate").setEnabled(False)
    for angle in angles:
        menu.addSeparator()
        for polarity, text in EXTREMES:
            a = menu.addAction(f"{text} di {angle}")
            a.triggered.connect(lambda _=False, k=angle, p=polarity: pick(k, p))
    return menu
