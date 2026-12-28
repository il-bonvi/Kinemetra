"""I riquadri del Confronto: aggiungerli, toglierli, scegliere il riferimento e caricare i video
(parte di DuelRoom)."""

from __future__ import annotations

from pathlib import Path

from kinemetra.ui.duel_picker import Choice
from kinemetra.ui.duel_slot import DuelSlot, identity


AUTO = "auto"            # la prima rep di quel video che nessun altro riquadro sta mostrando


def free_rep(n_reps: int, used: set) -> int | None:
    """Indice della prima rep non in `used` (la prima se sono tutte prese), o None se non ci sono rep."""
    if not n_reps:
        return None
    return next((i for i in range(n_reps) if i not in used), 0)


class DuelVideos:
    # --- riquadri --------------------------------------------------------------------------
    def _add_slot(self) -> DuelSlot:
        slot = DuelSlot(*identity(len(self.slots)))
        self.slots.append(slot)
        slot.set_choices(self._choices)
        slot.chosen.connect(lambda path, s=slot: self.load(s, path))
        slot.changed.connect(self.refresh)
        slot.reference_requested.connect(lambda s=slot: self.set_reference(s))
        slot.remove_requested.connect(lambda s=slot: self.remove_video(s))
        slot.layer_toggled.connect(self._redraw)
        slot.view.element_clicked.connect(
            lambda kind, key, pos, s=slot: self.skeleton.show_hits([(s.tag, s.path, kind, key)], pos))
        self.clock.playing_changed.connect(slot.view.set_fast)    # in riproduzione, ridimensionamento veloce
        self.grid.add(slot)
        return slot

    def add_video(self) -> None:
        slot = self._add_slot()
        self._suggest(slot)
        self._relabel()
        self.refresh()

    def remove_video(self, slot: DuelSlot) -> None:
        if len(self.slots) <= 2:
            return
        self.loader.drop(slot)
        self.slots.remove(slot)
        self._shown.pop(slot, None)
        self.grid.remove(slot)
        if self.ref is slot:
            self.ref = self.slots[0]
            self.size.reset()
        slot.deleteLater()
        self._relabel()
        self.refresh()

    def set_reference(self, slot: DuelSlot) -> None:
        if slot is self.ref:
            return
        self.ref = slot
        self.size.reset()
        self._relabel()
        self.refresh()

    def _relabel(self) -> None:
        for i, s in enumerate(self.slots):
            s.set_identity(*identity(i))
            s.set_role(s is self.ref, len(self.slots) > 2)

    def set_aspect(self, aspect: float) -> None:
        if abs(aspect - self.grid.aspect) > 0.01:
            self.grid.aspect = aspect
            self.grid.arrange()

    # --- caricamento -----------------------------------------------------------------------
    def enter(self, choices: list[Choice]) -> None:
        """All'ingresso: elenco aggiornato e video gia' scelti riletti (rep e correzioni possono essere cambiate)."""
        self.skeleton.looks.forget()                              # nell'editor possono essere cambiati
        self._choices = choices
        for s in self.slots:
            source, rep = s.source, s.rep
            s.set_choices(choices)
            if source:
                self.load(s, source, rep)
        self.setFocus()

    def leave(self) -> None:
        self.clock.pause()

    def load(self, slot: DuelSlot, path: str, rep: int | str | None = AUTO) -> None:
        self.clock.pause()
        self.say(f"Carico {Path(path).name}…")
        self.loader.load(slot, path, rep)

    def _loaded(self, slot: DuelSlot, path: str, lift, working: Path, reps, rep) -> None:
        self.say("")
        title = slot.titles.get(path, Path(path).stem)
        lift.label = f"{slot.tag}: {title}"
        if slot is not self.ref and slot.source != path:
            self.size.reset(slot)
        self._shown.pop(slot, None)
        if rep == AUTO:
            rep = free_rep(len(reps), {s.rep for s in self.slots if s is not slot and s.path == working})
        slot.set_loaded(path, title, lift, working, reps, rep)
        if slot is self.ref:
            for other in self.slots:
                self._suggest(other)

    def _suggest(self, slot: DuelSlot) -> None:
        """Un riquadro vuoto propone la stessa alzata del riferimento."""
        if slot is self.ref or slot.full is not None or self.ref is None or not self.ref.source:
            return
        picked = next((c for c in slot.picker.choices if c.path == self.ref.source), None)
        if picked is not None:
            slot.picker.suggest_lift(picked.lift)

    def _failed(self, slot: DuelSlot, message: str) -> None:
        slot.show_picker()
        self.say(message)
