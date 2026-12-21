"""Correzione dei punti: collega vista, scheda Correggi, archivio delle correzioni e analisi."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor

from kinemetra.corrections import (AUTO, CONFIRMED, CORRECTED, Corrections, load_corrections,
                                   save_corrections)
from kinemetra.corrections.store import INTERPOLATED, OCCLUDED
from kinemetra.io import load_cache
from kinemetra.pose.skeleton import INDEX
from kinemetra.ui.analysis_controller import AnalysisController
from kinemetra.ui.correct_panel import CorrectPanel, point_label
from kinemetra.ui.video_view import VideoView

_BADGE = {AUTO: ("Non rivisto", QColor(150, 150, 150)), CORRECTED: ("Corretto, da confermare", QColor(255, 170, 40)),
          CONFIRMED: ("Frame confermato", QColor(80, 200, 120))}


class CorrectController(QObject):
    message = Signal(str)
    seek_requested = Signal(int)
    reviewed_changed = Signal(object, object)   # frame confermati, frame da confermare (per la timeline)

    def __init__(self, view: VideoView, panel: CorrectPanel, analysis: AnalysisController, parent=None) -> None:
        super().__init__(parent)
        self.view, self.panel, self.analysis = view, panel, analysis
        self.corr: Corrections | None = None
        self._video = None
        self._index = 0
        self._names: list[str] = []                       # punti scelti
        self._ends: dict[str, int] = {}                   # estremi A e B dell'intervallo
        view.editor.moved.connect(self._on_moved)
        view.editor.selected.connect(self._on_selected)
        p = panel
        p.edit_toggled.connect(self.set_editing)
        p.confirm_requested.connect(self.confirm_toggle)
        p.restore_frame_requested.connect(self.restore_frame)
        p.restore_point_requested.connect(self.restore_point)
        p.occluded_toggled.connect(self.set_occluded)
        p.interpolate_requested.connect(self.interpolate_prev)
        p.mark_requested.connect(self.mark)
        p.confirm_range_requested.connect(self.confirm_range)
        p.confirm_pending_requested.connect(self.confirm_pending)
        p.fill_requested.connect(self.fill_from)
        p.undo_requested.connect(self.undo)
        p.redo_requested.connect(self.redo)
        p.neighbor_requested.connect(self.goto_neighbor)
        p.frame_requested.connect(self.seek_requested)
        analysis.result_changed.connect(self._sync)

    # --- stato -------------------------------------------------------------------------
    def _sync(self) -> None:
        """Cambia l'analisi (video aperto, analisi nuova o ricalcolata)."""
        a, video = self.analysis.analysis, self.analysis.video
        if a is None or video is None:
            self.corr, self._video, self._names = None, None, []
            self.panel.set_enabled(False)
            self.view.editor.set_enabled(False)
            self.view.editor.set_marks({}, None)
            self.reviewed_changed.emit([], [])
            return
        if video != self._video or self.corr is None:
            self._video, self._names, self._ends = video, [], {}
            self._show_ends()
            try:
                self.corr = load_corrections(video) or Corrections(a.meta.model)
            except ValueError as exc:
                self.corr = Corrections(a.meta.model)
                self.message.emit(f"{exc}. Parto da correzioni vuote (il file non viene toccato finché non correggi).")
            self.panel.set_enabled(True)
        self._refresh()

    def on_frame(self, index: int) -> None:
        self._index = index
        if self.corr is not None:
            self._refresh()

    def set_editing(self, on: bool) -> None:
        on = on and self.corr is not None
        self.panel.set_editing(on)
        self.view.editor.set_enabled(on)
        self._refresh()

    def toggle_editing(self) -> None:
        self.set_editing(not self.view.editor.enabled)

    def _on_selected(self, names: list[str]) -> None:
        self._names = list(names)
        self._refresh()

    def _refresh(self) -> None:
        c, i = self.corr, self._index
        if c is None:
            return
        status, pts = c.status(i), c.points_at(i)
        self.panel.set_frame(status, len(pts), status == CONFIRMED)
        names = self._names
        self.view.editor.set_selected(names)
        self.panel.set_point([point_label(n) for n in names],
                             bool(names) and all(pts.get(n, 0) & OCCLUDED for n in names),
                             any(n in pts for n in names))
        marks = {n: "interpolated" if f & INTERPOLATED else "occluded" if f & OCCLUDED else "corrected"
                 for n, f in pts.items()}
        self.view.editor.set_marks(marks, _BADGE[status])
        self.panel.set_history(c.can_undo(), c.can_redo())
        conf, pend = c.frames(CONFIRMED), c.frames(CORRECTED)
        self.reviewed_changed.emit(conf, pend)
        self.panel.set_frames([(f, c.status(f), len(c.points_at(f))) for f in c.frames()], i)
        n_conf, n_pend = len(conf), len(pend)
        self.panel.set_summary(f"Frame confermati: {n_conf} · corretti da confermare: {n_pend}. "
                               "Le correzioni si salvano da sole accanto al video (.corr.json).")

    # --- modifiche ---------------------------------------------------------------------
    def _commit(self, text: str, *, points_changed: bool = True) -> None:
        save_corrections(self._video, self.corr)
        if points_changed:
            self.analysis.refresh_points()             # ricalcola angoli e grafico con la correzione
        self._refresh()
        self.message.emit(text)

    @staticmethod
    def _what(names: list[str]) -> str:
        return point_label(names[0]) if len(names) == 1 else f"{len(names)} punti"

    def _original(self, name: str) -> tuple[float, float]:
        """Dove il modello aveva messo il punto in questo frame (la cache non si modifica mai)."""
        xy = load_cache(self._video)[0][self._index, INDEX[name], :2]
        return (float(xy[0]), float(xy[1]))

    def _on_moved(self, name: str, x: float, y: float) -> None:
        if self.corr is None:
            return
        ox, oy = self._original(name)
        if not (np.isfinite(ox) and np.isfinite(oy)):      # il modello non l'aveva trovato
            ox, oy = x, y
        self.corr.move(self._index, name, (x, y), (ox, oy))
        if name not in self._names:
            self._names = [name]
        self._commit(f"Frame {self._index + 1}: {point_label(name)} spostata.")

    def set_occluded(self, on: bool) -> None:
        names = self._names
        if self.corr is None or not names:
            return
        with self.corr.batch():
            for name in names:
                xy = self.analysis.analysis.proc.points[self._index, INDEX[name], :2]
                ox, oy = self._original(name)
                cur = (float(xy[0]), float(xy[1]))
                if np.all(np.isfinite(cur)):
                    self.corr.move(self._index, name, cur, (ox, oy) if np.isfinite(ox) else cur, occluded=on)
        self._commit(f"{self._what(names)}: {'nascosto (a stima)' if on else 'visibile'}.")

    def toggle_occluded(self) -> None:
        if self._names and self.corr is not None:
            self.set_occluded(not all(self.corr.is_occluded(self._index, n) for n in self._names))

    def confirm_toggle(self) -> None:
        if self.corr is None:
            return
        on = self.corr.status(self._index) != CONFIRMED
        self.corr.confirm(self._index, on)
        self._commit(f"Frame {self._index + 1} {'confermato' if on else 'non più confermato'}.", points_changed=False)

    def restore_point(self) -> None:
        if self.corr is None or not self._names:
            return
        with self.corr.batch():
            for name in self._names:
                self.corr.restore(self._index, name)
        self._commit(f"{self._what(self._names)}: di nuovo come il modello.")

    def restore_frame(self) -> None:
        if self.corr is None:
            return
        self.corr.restore_frame(self._index)
        self._commit(f"Frame {self._index + 1}: correzioni tolte.")

    def interpolate_prev(self) -> None:
        """Riempie i frame tra l'ultimo frame corretto di ogni punto scelto e il frame corrente."""
        c, i = self.corr, self._index
        if c is None or not self._names:
            return
        todo = []                                        # (punto, frame di partenza)
        for name in self._names:
            prev = [f for f in c.frames() if f < i and c.point(f, name) is not None]
            if c.point(i, name) is not None and prev:
                todo.append((name, prev[-1]))
        if not todo:
            here = any(c.point(i, n) is not None for n in self._names)
            self.message.emit("Nessun frame precedente corretto per questo punto." if here else
                              "Sposta prima il punto in questo frame (anche di poco), poi interpola.")
            return
        raw = load_cache(self._video)[0]
        with c.batch():
            n = sum(len(c.interpolate(first, i, name, raw)) for name, first in todo)
        missing = len(self._names) - len(todo)
        self._commit(f"{self._what([t[0] for t in todo])}: {n} posizioni interpolate fino al frame {i + 1}"
                     + (f"; {missing} senza due estremi, non toccati." if missing else "."))

    def mark(self, which: str) -> None:
        """Segna il frame corrente come estremo A o B dell'intervallo."""
        if self.corr is None:
            return
        self._ends[which] = self._index
        self._show_ends()
        self.message.emit(f"{which}: frame {self._index + 1}.")

    def confirm_range(self) -> None:
        """Conferma tutti i frame da A a B (compresi): vale anche dove non hai corretto nulla."""
        a, b = self._ends.get("A"), self._ends.get("B")
        if self.corr is None or a is None or b is None:
            self.message.emit("Segna prima A e B.")
            return
        first, last = min(a, b), max(a, b)
        done = self.corr.confirm_range(range(first, last + 1))
        self._commit(f"Confermati {len(done)} frame ({first + 1}–{last + 1}).", points_changed=False)

    def confirm_pending(self) -> None:
        """Conferma tutti i frame corretti ma non ancora confermati."""
        if self.corr is None:
            return
        done = self.corr.confirm_range(self.corr.frames(CORRECTED))
        self._commit(f"Confermati {len(done)} frame.", points_changed=False)

    def export_training(self, folder: str) -> None:
        """Esporta i frame confermati (immagini + annotazioni COCO) nella cartella scelta."""
        from kinemetra.training import export_coco
        if self.corr is None or not self._video:
            return
        if not self.corr.frames(CONFIRMED):
            self.message.emit("Nessun frame confermato da esportare.")
            return
        try:
            n = export_coco(self._video, folder)
        except Exception as exc:                      # file mancante, OpenCV assente, disco pieno…
            self.message.emit(f"Export non riuscito: {exc}")
            return
        self.message.emit(f"Esportati {n} frame confermati in {folder}.")

    def _show_ends(self) -> None:
        a, b = self._ends.get("A"), self._ends.get("B")
        self.panel.set_ends(None if a is None else a + 1, None if b is None else b + 1)

    def fill_from(self, which: str) -> None:
        """Tutti i frame tra A e B (compresi) avranno i punti scelti dove sono nel frame `which`."""
        c = self.corr
        if c is None:
            return
        if not self._names:
            self.message.emit("Scegli prima i punti: clic, Ctrl+clic o riquadro sul video.")
            return
        a, b = self._ends.get("A"), self._ends.get("B")
        if a is None or b is None:
            self.message.emit("Segna prima A e B (frame corrente: pulsanti Segna A / Segna B).")
            return
        src = a if which == "A" else b
        first, last = min(a, b), max(a, b)
        points = self.analysis.analysis.proc.points[src]
        found = {n: (float(points[INDEX[n], 0]), float(points[INDEX[n], 1])) for n in self._names}
        found = {n: xy for n, xy in found.items() if np.all(np.isfinite(xy))}
        if not found:
            self.message.emit("In quel frame i punti scelti non sono stati trovati: spostali prima a mano.")
            return
        raw = load_cache(self._video)[0]
        with c.batch():
            for name, xy in found.items():
                c.hold(first, last, name, xy, raw, occluded=c.is_occluded(src, name), keep=src)
        missing = len(self._names) - len(found)
        self._commit(f"{self._what(list(found))}: come nel frame {src + 1}, per i frame {first + 1}–{last + 1}"
                     + (f"; {missing} non trovati in quel frame." if missing else "."))

    def goto_neighbor(self, direction: int) -> None:
        """Salta al frame rivisto (con correzioni o conferma) precedente (-1) o successivo (+1)."""
        if self.corr is None:
            return
        frames = self.corr.frames()
        target = [f for f in frames if f < self._index][-1:] if direction < 0 else [f for f in frames if f > self._index][:1]
        if target:
            self.seek_requested.emit(target[0])
        else:
            self.message.emit("Nessun altro frame rivisto in quella direzione.")

    def undo(self) -> None:
        self._history(self.corr.undo() if self.corr else None, "Annullato.")

    def redo(self) -> None:
        self._history(self.corr.redo() if self.corr else None, "Ripetuto.")

    def _history(self, frame: int | None, text: str) -> None:
        if frame is None:
            return
        self._commit(text)
        self.seek_requested.emit(frame)
