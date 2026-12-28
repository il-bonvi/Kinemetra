"""Punti chiave nel Confronto: ricerca automatica da un angolo e salvataggio accanto ai video."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QMenu, QWidget

from kinemetra.compare import Lift, auto_keyframes, match_keys_all
from kinemetra.reps import load_reps, save_reps

EXTREMES = (("min", "Minimo"), ("max", "Massimo"))


def keys_note(lifts: list[Lift], tags: list[str]) -> str:
    """Cosa c'e' da sapere sull'allineamento per punti chiave ("" se corrispondono tutti)."""
    used = match_keys_all(lifts)
    if not used[0].keys:
        where = " e ".join(tags) if len(tags) == 2 else "tutti i video"
        return f"Nessun punto chiave con lo stesso nome in {where} (K nel video): allineo su inizio e fine."
    alone = [f"{tag}: {', '.join(n for n in all_.key_names if n not in kept.key_names)}"
             for tag, all_, kept in zip(tags, lifts, used) if len(all_.keys) > len(kept.keys)]
    return f"Punti chiave non usati (solo in {'; in '.join(alone)})." if alone else ""


def find_keys(targets: list[tuple[Path, Lift]], angle: str, polarity: str) -> tuple[dict, int]:
    """Un punto chiave per alzata, all'estremo di `angle`, chiamato come la ricerca («min knee»): cosi'
    si corrispondono in A e in B, e quelli segnati a mano restano.

    Restituisce ({video: tutti i suoi punti chiave con nome}, quante alzate senza un estremo evidente).
    """
    saved, missing, name = {}, 0, f"{polarity} {angle}"
    for video, lift in targets:
        found = auto_keyframes(lift.values[angle], lift.start, lift.end, polarity=polarity, n=1)
        if not found:
            missing += 1
            continue
        reps = load_reps(video)
        for k in reps.keys_in(lift.start, lift.end):
            if reps.names[k].casefold() == name.casefold():
                reps.remove_key(k)
        if found[0] not in reps.names:                  # sullo stesso frame c'e' gia' il tuo: resta
            reps.add_key(found[0], name)
        save_reps(video, reps)
        saved[video] = dict(reps.names)
    return saved, missing


def keys_menu(angles: list[str], pick: Callable[[str, str], None], parent: QWidget | None = None) -> QMenu:
    menu = QMenu(parent)
    menu.addAction("Nelle rep mostrate (quelli segnati a mano restano)").setEnabled(False)
    for angle in angles:
        menu.addSeparator()
        for polarity, text in EXTREMES:
            a = menu.addAction(f"{text} di {angle}")
            a.triggered.connect(lambda _=False, k=angle, p=polarity: pick(k, p))
    return menu


def keys_popup(room) -> None:
    """Il menu «Trova punti chiave» del Confronto (`room`: DuelRoom)."""
    if room._aligned is None:
        return
    angles = room.graphs.visible_keys() or room._aligned[0].keys
    room._menu = keys_menu(angles, lambda angle, polarity: apply_found(room, angle, polarity), room)
    room._menu.popup(room.graphs.find.mapToGlobal(room.graphs.find.rect().topLeft()))


def apply_found(room, angle: str, polarity: str) -> None:
    """Cerca, salva nei video, aggiorna la stanza e l'editor."""
    targets = [(s.path, s.lift()) for s in room.slots if s.lift() is not None]
    try:
        saved, missing = find_keys(targets, angle, polarity)
    except (OSError, ValueError) as exc:
        room.say(f"Punti chiave non salvati: {exc}")
        return
    for video, keys in saved.items():
        for s in room.slots:
            if s.path == video:
                s.reps.names = dict(keys)
        room.keys_changed.emit(video)
    if saved:
        room.keys_chip.setChecked(True)
    room.refresh()
    if missing:
        room.say(f"Nessun estremo evidente di {angle} in {missing} alzata/e: segnalo a mano (K nel video).")
