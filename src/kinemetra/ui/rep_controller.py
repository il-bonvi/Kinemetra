"""Ripetizioni nella finestra principale: segna, salta, ripeti, salva accanto al video."""

from __future__ import annotations

from pathlib import Path

from kinemetra.reps import RepList, load_reps, reps_path, save_reps
from kinemetra.ui import key_names


class RepController:
    def __init__(self, win, bar) -> None:
        self.win, self.bar = win, bar
        self.reps = RepList()
        self.video: Path | None = None
        self.current: int | None = None
        self.looping = False
        self.locked = False                  # lucchetto: resta finche' non lo si toglie, anche cambiando video
        win.transport.lock.show()
        win.transport.lock_toggled.connect(self.set_locked)
        bar.picked.connect(self.go)
        bar.step.connect(self.step)
        bar.mark.connect(self.mark)
        bar.remove.connect(self.remove)
        bar.loop_toggled.connect(self.toggle_loop)
        bar.toggle_key.connect(self.toggle_key)
        win.timeline.key_moved.connect(self.drag_key)
        win.timeline.key_released.connect(self._save)
        win.timeline.key_rename.connect(self.rename_key)
        bar.set_in.connect(win.set_in)
        bar.set_out.connect(win.set_out)
        win.timeline.rep_edge_moved.connect(self.drag_edge)
        win.timeline.rep_edge_released.connect(self._save)

    def set_locked(self, locked: bool) -> None:
        self.locked = locked
        self.win.timeline.set_locked(locked)
        self.bar.set_locked(locked)
        self._say("Barra bloccata." if locked else "Barra sbloccata.")

    def blocked(self) -> bool:
        """True (con un avviso) se il lucchetto impedisce la modifica."""
        if self.locked:
            self._say("Barra bloccata: sblocca col lucchetto per modificare.")
        return self.locked

    def set_video(self, video: Path, n_frames: int) -> str | None:
        """Carica le rep del video. Restituisce un avviso se il file c'era ma non si legge."""
        self.video, warning = video, None
        try:
            self.reps = load_reps(video, n_frames)
        except ValueError as exc:
            self.reps = RepList()
            path = reps_path(video)
            path.replace(path.with_name(path.name + ".bak"))     # non lo si sovrascrive
            warning = f"{exc} (messo da parte come .bak)."
        self.bar.show()
        self._show(self.reps.at(self.win.player.index))
        return warning

    def on_frame(self, i: int) -> None:
        current = self.reps.at(i)
        if current != self.current:
            self._show(current)
            if not self.win.player.playing:       # in riproduzione il ciclo resta quello partito
                self._apply_loop()

    def mark(self) -> None:
        win = self.win
        if self.video is None or not win.player.loaded or self.blocked():
            return
        if win.mark_in is None:
            self._say("Segna prima l'inizio (I), poi la fine (O) o fermati sul frame finale, e premi M.")
            return
        end = win.player.index if win.mark_out is None else win.mark_out
        try:
            i = self.reps.add(win.mark_in, end)
        except ValueError as exc:
            self._say(str(exc))
            return
        win.mark_in = win.mark_out = None
        self._save()
        self._show(self.reps.at(win.player.index))
        win._refresh()
        self._say(f"Rep {i + 1} segnata ({len(self.reps)} in tutto).")

    def remove(self) -> None:
        """Toglie la rep corrente e rimette i suoi estremi sui marcatori, per poterla correggere."""
        if self.current is None or self.blocked():
            return
        n, rep = self.current + 1, self.reps.remove(self.current)
        self.win.mark_in, self.win.mark_out = rep.start, rep.end
        self._save()
        self._show(self.reps.at(self.win.player.index))
        self.win._refresh()
        self._say(f"Rep {n} eliminata: inizio e fine sono sui marcatori (M per rimetterla).")

    def drag_edge(self, i: int, edge: str, frame: int) -> None:
        """Bordo trascinato sulla timeline: il video mostra il frame; si salva al rilascio."""
        p = self.win.player
        p.pause()
        got = self.reps.move(i, edge, frame, p.n_frames)
        p.seek(got)
        self._show(i)
        self.win._refresh()

    def toggle_key(self) -> None:
        """K: mette il punto chiave sul frame corrente (chiedendo il nome) o toglie quello che c'e'."""
        if self.video is None or not self.win.player.loaded or self.blocked():
            return
        p = self.win.player
        frame = p.index
        if frame in self.reps.names:
            text = f"Punto chiave «{self.reps.remove_key(frame)}» tolto."
        else:
            p.pause()
            frame = p.index
            i = self.reps.at(frame)
            used = [n for k, n in self.reps.names.items()
                    if i is None or self.reps[i].start <= k <= self.reps[i].end]
            name = key_names.ask_name(self.win, key_names.suggest(used))
            if name is None:
                return
            self.reps.add_key(frame, name)
            text = f"Punto chiave «{name}» messo."
        self._save()
        self._show(self.current)
        self._say(text)

    def rename_key(self, i: int) -> None:
        frame = self.reps.keys[i]
        name = key_names.ask_name(self.win, self.reps.names[frame])
        if name is None:
            return
        self.reps.add_key(frame, name)
        self._save()
        self._show(self.current)

    def drag_key(self, i: int, frame: int) -> None:
        """Punto chiave trascinato sulla timeline: il video mostra il frame; si salva al rilascio."""
        p = self.win.player
        p.pause()
        p.seek(self.reps.move_key(i, frame, p.n_frames))
        self._show(self.reps.at(p.index))

    def go(self, i: int) -> None:
        """Salta all'inizio della rep `i`; se si stava riproducendo, continua da li'."""
        if not 0 <= i < len(self.reps):
            return
        p = self.win.player
        was_playing = p.playing
        p.pause()
        self._show(i)
        self._apply_loop()
        p.seek(self.reps[i].start)
        if was_playing:
            p.play()

    def step(self, delta: int) -> None:
        i = self.reps.neighbor(self.win.player.index, delta)
        if i is None:
            self._say("Nessuna rep " + ("successiva." if delta > 0 else "precedente."))
        else:
            self.go(i)

    def toggle_loop(self) -> None:
        self.set_loop(not self.looping)
        self._say("Ripetizione della rep corrente: " + ("attiva" if self.looping else "spenta"))

    def set_loop(self, on: bool) -> None:
        was_playing = self.win.player.playing
        self.win.player.pause()
        self.looping = on
        self.bar.loop.setChecked(on)
        if on:
            self.win._loop_on = False             # un solo ciclo alla volta (L o Maiusc+L)
        self._apply_loop()
        if was_playing or (on and self.current is not None):
            self.win.player.play()

    def loop_range(self) -> tuple[int, int] | None:
        if not self.looping or self.current is None:
            return None
        rep = self.reps[self.current]
        return rep.start, rep.end

    def _apply_loop(self) -> None:
        self.win._refresh()

    def _show(self, current: int | None) -> None:
        self.current = current
        rep = None if current is None else self.reps[current]
        fps = self.win.player.fps
        self.bar.set_state(len(self.reps), current, None if rep is None else (rep.end - rep.start) / fps)
        spans = [(r.start, r.end) for r in self.reps]
        self.win.timeline.set_reps(spans, current)
        self.win.timeline.set_keys(self.reps.keys, [self.reps.names[k] for k in self.reps.keys])
        self.win.graph.set_reps(spans)
        self.win.analysis.redraw_overlay()      # le scie vivono dentro le rep
        if hasattr(self.win, "discs"):          # i disegni del bilanciere vivono dentro le rep
            self.win.discs.reps_changed()

    def _save(self) -> None:
        try:
            save_reps(self.video, self.reps)
        except OSError as exc:
            self._say(f"Rep non salvate: {exc}")

    def _say(self, text: str) -> None:
        self.win.statusBar().showMessage(text)
