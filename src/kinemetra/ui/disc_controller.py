"""Disegno dei dischi: collega editor sul video, sezione della scheda, archivio e traiettoria."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QMessageBox, QProgressDialog

from kinemetra.barbell.annotations import Annotations, load_annotations, save_annotations
from kinemetra.barbell.disc_follow import follow_disc
from kinemetra.barbell.shapes import PLATE
from kinemetra.ui.gray_reader import GrayReader
from kinemetra.ui.bar_controller import BarController
from kinemetra.ui.disc_section import DiscSection
from kinemetra.ui.video_view import VideoView


class DiscController(QObject):
    message = Signal(str)
    seek_requested = Signal(int)
    marks_changed = Signal(object, object)   # frame disegnati, frame da controllare (per la timeline)

    def __init__(self, view: VideoView, section: DiscSection, bar: BarController, reps, parent=None) -> None:
        """`reps`: funzione che dà le ripetizioni del video (si disegna solo dentro di esse)."""
        super().__init__(parent)
        self.view, self.section, self.bar, self.editor = view, section, bar, view.discs
        self.reps = reps
        self._span: tuple[int, int] | None = None   # rep in cui si trova il frame corrente
        self.video: Path | None = None
        self.n, self.fps = 0, 0.0
        self.ann = Annotations()
        self._index = 0
        self._hide_guess = False  # nei frame non disegnati non mostrare la proposta
        self._locked = False      # file illeggibile: non si disegna, per non sovrascriverlo
        self.editor.edited.connect(self._on_edited)
        self.editor.message.connect(self.message)
        s = section
        s.draw_toggled.connect(self.set_active)
        s.confirm_requested.connect(self.confirm)
        s.five_toggled.connect(self.editor.set_five)
        s.hide_toggled.connect(self.set_hide_guess)
        s.follow_requested.connect(self.editor.follow_selected)
        s.delete_requested.connect(self.editor.delete_selected)
        s.undo_requested.connect(self.undo)
        s.redo_requested.connect(self.redo)
        s.neighbor_requested.connect(self.goto_neighbor)
        s.clear_rep_requested.connect(self.clear_rep)
        s.track_requested.connect(self.track)
        s.set_enabled(False)

    @property
    def active(self) -> bool:
        return self.editor.enabled

    def set_video(self, video: Path | None, info) -> None:
        self.set_active(False)
        self.video, self.n, self.fps = video, info.n_frames if info else 0, info.fps if info else 0.0
        self.ann, self._locked, self._index, self._span = Annotations(), False, 0, None
        if video is not None:
            try:
                self.ann = load_annotations(video)
            except ValueError as exc:
                self._locked = True
                self.message.emit(f"{exc}: disegno bloccato per non sovrascriverlo.")
        self.section.set_enabled(video is not None and not self._locked)
        self.reps_changed()

    def set_active(self, on: bool) -> None:
        on = on and self.video is not None and not self._locked
        if self.section.draw.isChecked() != on:
            self.section.draw.setChecked(on)     # richiama questa funzione
            return
        if on == self.editor.enabled:
            return
        if on:
            self.bar.cancel()
        self.editor.set_enabled(on)
        self.bar.set_drawing(on)
        self._show()

    def toggle(self) -> None:
        self.set_active(not self.active)

    def set_hide_guess(self, on: bool) -> None:
        self._hide_guess = on
        self._show()

    def on_frame(self, index: int) -> None:
        if index != self._index:
            self.editor.rim = []
        self._index = index
        if self._rep()[1] != self._span:       # entrati in un'altra rep: risultati suoi
            self._update_trajectory()
        self._show()

    def _rep(self) -> tuple[int | None, tuple[int, int] | None]:
        """(numero da 0, (inizio, fine)) della rep del frame corrente, o (None, None)."""
        reps = self.reps()
        i = reps.at(self._index)
        return (None, None) if i is None else (i, (reps[i].start, reps[i].end))

    def reps_changed(self) -> None:
        """Rep segnate, spostate o tolte (o video nuovo)."""
        self._update_trajectory()
        self._show()

    def _show(self) -> None:
        number, span = self._rep()
        discs, saved = self.ann.shown(self._index, span) if self.video and span else ([], False)
        hidden = bool(discs) and not saved and self._hide_guess
        self.editor.allowed = span is not None
        self.editor.set_discs([] if hidden else discs, saved)      # nascosta = non si può confermare
        drawn = self.ann.marked(span) if span else []
        self.section.clear_rep.setEnabled(bool(drawn))
        if self.video is None:
            text = ""
        elif not len(self.reps()):
            text = "Segna prima le rep: inizio [I], fine [O], poi [M]. Si disegna solo dentro le rep."
        elif span is None:
            text = f"Frame {self._index + 1}: fuori dalle rep, qui non si disegna."
        else:
            where = ("disegnato" if saved else "proposta nascosta" if hidden
                     else "proposta (tratteggiata)" if discs else "vuoto")
            if saved and any(d.auto for d in discs):
                where = "seguito in automatico (controlla)"
            text = f"Rep {number + 1} · frame {self._index + 1}: {where} · {len(drawn)} disegnati nella rep"
        self.section.status.setText(text)

    # --- modifiche ---------------------------------------------------------------------
    def _on_edited(self, discs: list) -> None:
        if self.ann.set_frame(self._index, discs):
            self._changed()

    def _changed(self) -> None:
        try:
            save_annotations(self.video, self.ann)
        except OSError as exc:
            self.message.emit(f"Dischi non salvati: {exc}")
        self._update_trajectory()
        self._show()

    def _update_trajectory(self) -> None:
        """Risultati della rep corrente; sul video esportato e per la scala valgono tutte."""
        spans = [(r.start, r.end) for r in self.reps()]
        number, self._span = self._rep()
        auto = [i for i in self.ann.marked() if any(d.auto for d in self.ann.frames[i])]
        self.marks_changed.emit([i for i in self.ann.marked() if i not in set(auto)], auto)
        current = self.ann.trajectory(self.n, self.fps, [self._span]) if self._span else None
        self.bar.set_manual(current, self.ann.trajectory(self.n, self.fps, spans),
                            None if number is None else number + 1)

    def clear_rep(self) -> None:
        number, span = self._rep()
        drawn = self.ann.marked(span) if span else []
        if not drawn:
            return
        answer = QMessageBox.question(
            self.section, "Cancella i disegni della rep",
            f"Cancellare i dischi disegnati nella rep {number + 1} ({len(drawn)} frame)?\n"
            "Le altre rep restano. Finché il video è aperto si recupera con Annulla.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.ann.clear(span)
            self._changed()

    def track(self) -> None:
        """Segue il disco di questo frame fino a fine rep. I frame disegnati a mano restano."""
        number, span = self._rep()
        if not self.active or span is None:
            return
        start = self._index
        lead = next((d for d in self.ann.frames.get(start, []) if d.follow and d.kind == PLATE), None)
        if lead is None:
            self.message.emit("Prima disegna (o conferma con Invio) il disco di questo frame.")
            return
        keep = {i: d for i in self.ann.keyframes(span) if i > start
                for d in self.ann.frames[i] if d.follow and not d.auto}
        progress = QProgressDialog("Seguo il disco…", "Ferma", start, span[1], self.section)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(400)
        found, last, cancelled = {}, start, False
        reader = GrayReader(self.video)
        try:
            for i, disc in follow_disc(reader.read, start, span[1], lead, keep):
                others = [d for d in self.ann.frames.get(i, []) if not d.follow]
                found[i], last = [disc] + others, i
                progress.setValue(i)
                if progress.wasCanceled():
                    cancelled = True
                    break
        finally:
            reader.close()
            progress.close()                 # attenzione: chiudere conta come «annullato»
        while last + 1 in keep:                      # dopo l'ultimo trovato ci sono già disegni tuoi
            last += 1
        stop = None if last >= span[1] or cancelled else last + 1
        # oltre il punto di arresto i vecchi automatici non valgono più
        if stop is not None:
            for i in self.ann.marked((stop, span[1])):
                if any(d.auto for d in self.ann.frames[i]):
                    found[i] = [d for d in self.ann.frames[i] if not d.auto]
        self.ann.set_frames(found)
        self._changed()
        if stop is not None:
            self.message.emit(f"Fermato al frame {stop + 1}: disco incerto. Disegnalo lì e premi Q.")
            self.seek_requested.emit(stop)
        else:
            self.message.emit(f"Seguito fino al frame {last + 1}: controlla i cerchi gialli.")

    def confirm(self, step: int | None = None) -> None:
        """Salva quello che si vede (anche la proposta) e avanza di `step` (default: passo lungo),
        senza uscire dalla rep; dall'ultimo frame va alla rep successiva."""
        number, span = self._rep()
        if not self.active or span is None:
            return
        discs = [replace(d, auto=False) for d in self.editor.discs]
        if not discs:
            self.message.emit("Niente da confermare: disegna il disco.")
            return
        self._on_edited(discs)
        if self._index < span[1]:
            self.seek_requested.emit(min(self._index + (step or self.section.step.value()), span[1]))
            return
        reps = self.reps()
        following = next((r.start for r in reps if r.start > self._index), None)
        if following is None:
            self.message.emit("Ultima rep completata.")
        else:
            self.message.emit(f"Rep {number + 1} completata.")
            self.seek_requested.emit(following)

    def undo(self) -> None:
        if self.editor.drop_rim_point():      # prima i punti sul bordo non ancora usati
            return
        self._after(self.ann.undo())

    def redo(self) -> None:
        self._after(self.ann.redo())

    def _after(self, frame: int | None) -> None:
        if frame is None:
            return
        self._changed()
        if frame != self._index:
            self.seek_requested.emit(frame)

    def goto_neighbor(self, step: int) -> None:
        marked = sorted(self.ann.frames)
        found = [i for i in marked if (i - self._index) * step > 0]
        if found:
            self.seek_requested.emit(min(found) if step > 0 else max(found))

    def nudge(self, dx: int, dy: int) -> None:
        if self.active:
            self.editor.nudge(dx, dy)
