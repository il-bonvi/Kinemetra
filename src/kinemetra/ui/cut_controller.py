"""Modalita' taglio: barra al posto della timeline, nuovi tagli e «tieni solo i tagli»."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFile
from PySide6.QtWidgets import QMessageBox

from kinemetra.catalog import keep_cuts
from kinemetra.ingest import probe, trim
from kinemetra.ui import catalog_flow

NEW_CUT_SECONDS = 3.0


def move_to_trash(folder: Path) -> bool:
    result = QFile.moveToTrash(str(folder))
    return bool(result[0] if isinstance(result, tuple) else result)


class CutController:
    def __init__(self, win, bar) -> None:
        self.win, self.bar = win, bar
        self.trash = move_to_trash
        bar.seek_requested.connect(lambda i: (win.player.pause(), win.player.seek(i)))
        bar.edited.connect(win._refresh)
        bar.selected.connect(self.select)
        win.panel.selected_changed.connect(self.select)
        win.panel.new_requested.connect(self.new_cut)
        win.panel.play_requested.connect(self.play)
        win.panel.keep_requested.connect(self.keep_only)

    @property
    def active(self) -> bool:
        """True con lo strumento Tagli aperto."""
        return self.win.current_panel() is self.win.panel

    def set_mode(self) -> None:
        win = self.win
        win.editor.set_cutting(self.active)
        win.transport.lock.setVisible(not self.active and win.working is not None)
        if self.active:
            win.mark_in = win.mark_out = None
            self.bar.set_position(win.player.index)
        win._refresh()

    def select(self, i: int) -> None:
        self.bar.select(i)
        self.win.panel.select(self.bar.current)
        self.win._refresh()

    def new_cut(self, start: int | None = None) -> None:
        """Un taglio di qualche secondo dal frame mostrato (o dal primo tratto libero)."""
        win = self.win
        p = win.player
        if not p.loaded or win._worker:
            return
        at = p.index if start is None else start
        gap = win.segments.gap(at, p.n_frames)
        if gap is None:  # qui c'e' gia' un taglio: il primo tratto libero dopo, altrimenti prima
            free = [f for f in [s.end + 1 for s in win.segments] + [0]
                    if f < p.n_frames and win.segments.gap(f, p.n_frames)]
            if not free:
                win.statusBar().showMessage("Non c'è più spazio libero: accorcia un taglio.")
                return
            at = next((f for f in free if f > p.index), free[-1])
            gap = win.segments.gap(at, p.n_frames)
        end = min(gap[1], at + max(1, round(p.fps * NEW_CUT_SECONDS)) - 1)
        self.select(win.segments.add(at, end))
        p.pause()
        p.seek(at)

    def set_edge(self, edge: str) -> None:
        """Tasti I / O, sul taglio sotto il cursore (non conta quale e' scelto).

        Fuori dai tagli: I ne comincia uno nuovo, O allunga fino a qui quello precedente.
        """
        win = self.win
        if not win.player.loaded or win._worker:
            return
        pos = win.player.index
        cuts = list(enumerate(win.segments))
        i = next((i for i, s in cuts if s.start <= pos <= s.end), None)
        if i is None and edge == "end":
            i = max((i for i, s in cuts if s.end < pos), key=lambda k: win.segments[k].end, default=None)
        if i is None:
            if edge == "start":
                self.new_cut(pos)
            else:
                win.statusBar().showMessage("Qui prima non ci sono tagli: segna l'inizio [I].")
            return
        s = win.segments[i]
        self.select(win.segments.set(i, pos, s.end) if edge == "start" else win.segments.set(i, s.start, pos))

    def new_here(self) -> None:
        """Tasto X: apre i Tagli se serve e ne crea uno dal frame mostrato."""
        if not self.win.player.loaded:
            return
        if not self.active:
            self.win.show_panel(self.win.panel)
        self.new_cut()

    def go_edge(self, edge: str) -> None:
        i = self.bar.current
        if 0 <= i < len(self.win.segments):
            self.win._goto(getattr(self.win.segments[i], edge))

    def step(self, delta: int) -> None:
        """Taglio precedente o successivo, col video sul suo inizio."""
        n = len(self.win.segments)
        if not self.active or not n:
            return
        i = self.bar.current
        i = max(0, min(n - 1, i + delta)) if i >= 0 else (0 if delta > 0 else n - 1)
        self.win.edit_segment(i)

    def play(self) -> None:
        """Riproduce in ciclo il taglio scelto."""
        win = self.win
        i = self.bar.current
        if not 0 <= i < len(win.segments):
            return
        win._loop_on = True
        win.reps.set_loop(False)
        win._refresh()
        win.player.pause()
        win.player.seek(win.segments[i].start)
        win.player.play()

    # --- tieni solo i tagli ------------------------------------------------------------
    def keep_only(self) -> None:
        win = self.win
        if not win.working or win._worker or not len(win.segments):
            return
        cat = catalog_flow.saved()
        entry = cat.entry_of(win.working) if cat else None
        if entry is None or not keep_cuts.is_main_video(entry, win.working):
            win.statusBar().showMessage("Apri il video originale dalla Libreria: questo non è il video di un'alzata.")
            return
        src = win.working
        pending = win.segments.pending()

        def job(report):
            out = []
            for k, s in enumerate(pending, 1):
                report(f"Esporto il taglio {k}/{len(pending)}…", (k - 1) / len(pending))
                out.append((s, trim(src, s.start, s.end)))
            return out

        def done(results):
            win._on_exported(results)
            self._confirm_and_keep(cat, entry)

        if pending:
            win._run(job, done)
        else:
            done([])

    def _confirm_and_keep(self, cat, entry) -> None:
        win = self.win
        try:
            for s in win.segments:
                if not s.output or probe(s.output).n_frames != s.n_frames:
                    raise ValueError("Un clip salvato non è completo.")
            clips = [s.output for s in win.segments]
            older = keep_cuts.other_clips(entry, win.working, [*clips, *win.segments.discarded])
        except Exception as exc:
            win.statusBar().showMessage(f"Non elimino niente. {exc}")
            return
        if not self._confirm(len(clips), len(older)):
            win.statusBar().showMessage("Clip salvati. L'originale è rimasto dov'era.")
            return
        first = clips[0]
        win.player.close()  # Windows non sposta una cartella con file aperti
        self.bar.release()
        win.duel.close_videos()
        try:
            made, trashed = keep_cuts.keep_only(cat, entry, clips + older, self.trash)
        except Exception as exc:
            win.open_path(str(entry.video_path))
            win.statusBar().showMessage(f"Non elimino niente. {exc}")
            return
        win.working = None
        win.library.refresh()
        opened = made[clips.index(first)].video_path
        win.open_path(str(opened))
        if not trashed:
            win._worker and win._worker.wait()
            QMessageBox.warning(win, "Originale non eliminato",
                                f"I tagli sono salvati, ma non sono riuscito a spostare nel Cestino:\n{entry.folder}")

    def _confirm(self, n: int, older: int) -> bool:
        extra = f"\nRestano anche {older} clip salvati in precedenza in questa cartella." if older else ""
        box = QMessageBox(self.win)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Tieni solo i tagli")
        box.setText(f"Tenere {n} tagli ed eliminare il video originale?")
        box.setInformativeText(
            "Ogni taglio diventa un video a sé nella Libreria, con lo stesso atleta, data, alzata e carico."
            f"{extra}\n\nVanno nel Cestino il video originale e tutto ciò che gli sta accanto: analisi, "
            "ripetizioni, correzioni, dischi disegnati, aspetto ed esportazioni. Non passano ai tagli.")
        yes = box.addButton("Elimina l'originale", QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(box.addButton("Annulla", QMessageBox.ButtonRole.RejectRole))
        box.exec()
        return box.clickedButton() is yes
