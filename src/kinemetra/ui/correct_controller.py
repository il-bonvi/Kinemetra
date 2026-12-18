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

    def __init__(self, view: VideoView, panel: CorrectPanel, analysis: AnalysisController, parent=None) -> None:
        super().__init__(parent)
        self.view, self.panel, self.analysis = view, panel, analysis
        self.corr: Corrections | None = None
        self._video = None
        self._index = 0
        self._name = ""                                   # punto scelto
        view.editor.moved.connect(self._on_moved)
        view.editor.selected.connect(self._on_selected)
        p = panel
        p.edit_toggled.connect(self.set_editing)
        p.confirm_requested.connect(self.confirm_toggle)
        p.restore_frame_requested.connect(self.restore_frame)
        p.restore_point_requested.connect(self.restore_point)
        p.occluded_toggled.connect(self.set_occluded)
        p.interpolate_requested.connect(self.interpolate_prev)
        p.undo_requested.connect(self.undo)
        p.redo_requested.connect(self.redo)
        analysis.result_changed.connect(self._sync)

    # --- stato -------------------------------------------------------------------------
    def _sync(self) -> None:
        """Cambia l'analisi (video aperto, analisi nuova o ricalcolata)."""
        a, video = self.analysis.analysis, self.analysis.video
        if a is None or video is None:
            self.corr, self._video, self._name = None, None, ""
            self.panel.set_enabled(False)
            self.view.editor.set_enabled(False)
            self.view.editor.set_marks({}, None)
            return
        if video != self._video or self.corr is None:
            self._video, self._name = video, ""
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

    def _on_selected(self, name: str) -> None:
        self._name = name
        self._refresh()

    def _refresh(self) -> None:
        c, i = self.corr, self._index
        if c is None:
            return
        status, pts = c.status(i), c.points_at(i)
        self.panel.set_frame(status, len(pts), status == CONFIRMED)
        name = self._name
        self.view.editor.set_selected(name)
        self.panel.set_point(point_label(name) if name else None, bool(pts.get(name, 0) & OCCLUDED),
                             name in pts)
        marks = {n: "interpolated" if f & INTERPOLATED else "occluded" if f & OCCLUDED else "corrected"
                 for n, f in pts.items()}
        self.view.editor.set_marks(marks, _BADGE[status])
        self.panel.set_history(c.can_undo(), c.can_redo())
        n_conf, n_pend = len(c.frames(CONFIRMED)), len(c.frames(CORRECTED))
        self.panel.set_summary(f"Frame confermati: {n_conf} · corretti da confermare: {n_pend}. "
                               "Le correzioni si salvano da sole accanto al video (.corr.json).")

    # --- modifiche ---------------------------------------------------------------------
    def _commit(self, text: str, *, points_changed: bool = True) -> None:
        save_corrections(self._video, self.corr)
        if points_changed:
            self.analysis.refresh_points()             # ricalcola angoli e grafico con la correzione
        self._refresh()
        self.message.emit(text)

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
        self._name = name
        self._commit(f"Frame {self._index + 1}: {point_label(name)} spostata.")

    def set_occluded(self, on: bool) -> None:
        name = self._name
        if self.corr is None or not name:
            return
        xy = self.analysis.analysis.proc.points[self._index, INDEX[name], :2]
        ox, oy = self._original(name)
        cur = (float(xy[0]), float(xy[1]))
        self.corr.move(self._index, name, cur, (ox, oy) if np.isfinite(ox) else cur, occluded=on)
        self._commit(f"{point_label(name)}: {'nascosto (a stima)' if on else 'visibile'}.")

    def toggle_occluded(self) -> None:
        if self._name and self.corr is not None:
            self.set_occluded(not self.corr.is_occluded(self._index, self._name))

    def confirm_toggle(self) -> None:
        if self.corr is None:
            return
        on = self.corr.status(self._index) != CONFIRMED
        self.corr.confirm(self._index, on)
        self._commit(f"Frame {self._index + 1} {'confermato' if on else 'non più confermato'}.", points_changed=False)

    def restore_point(self) -> None:
        if self.corr is None or not self._name:
            return
        self.corr.restore(self._index, self._name)
        self._commit(f"{point_label(self._name)}: tornata al modello.")

    def restore_frame(self) -> None:
        if self.corr is None:
            return
        self.corr.restore_frame(self._index)
        self._commit(f"Frame {self._index + 1}: correzioni tolte.")

    def interpolate_prev(self) -> None:
        """Riempie i frame tra l'ultimo frame corretto del punto scelto e il frame corrente."""
        c, name, i = self.corr, self._name, self._index
        if c is None or not name:
            return
        if c.point(i, name) is None:
            self.message.emit("Sposta prima il punto in questo frame (anche di poco), poi interpola.")
            return
        prev = [f for f in c.frames() if f < i and c.point(f, name) is not None]
        if not prev:
            self.message.emit("Nessun frame precedente corretto per questo punto.")
            return
        raw = load_cache(self._video)[0]
        done = c.interpolate(prev[-1], i, name, raw)
        self._commit(f"{point_label(name)}: interpolati {len(done)} frame ({prev[-1] + 1}–{i + 1}).")

    def undo(self) -> None:
        self._history(self.corr.undo() if self.corr else None, "Annullato.")

    def redo(self) -> None:
        self._history(self.corr.redo() if self.corr else None, "Ripetuto.")

    def _history(self, frame: int | None, text: str) -> None:
        if frame is None:
            return
        self._commit(text)
        self.seek_requested.emit(frame)
