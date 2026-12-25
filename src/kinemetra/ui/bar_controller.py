"""Collega interfaccia e flusso del bilanciere: traiettoria, scala, metriche."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from kinemetra.barbell import Scale, bar_metrics
from kinemetra.barbell.metrics import write_bar_csv
from kinemetra.barbell.scale import from_reference, from_sizes
from kinemetra.ingest.probe import VideoInfo
from kinemetra.ui.bar_graph import BarGraph
from kinemetra.ui.bar_panel import BarPanel
from kinemetra.ui.video_view import VideoView


class BarController(QObject):
    message = Signal(str)
    seek_requested = Signal(int)
    state_changed = Signal()  # e' cambiata la presenza della traiettoria (per mostrare il grafico)

    def __init__(self, view: VideoView, graph: BarGraph, panel: BarPanel, parent=None) -> None:
        super().__init__(parent)
        self.view, self.graph, self.panel = view, graph, panel
        self.video: Path | None = None
        self.info: VideoInfo | None = None
        self.traj = None               # la rep corrente: metriche, grafico, disegno
        self.full = None               # tutte le rep: scala e video esportato
        self.rep: int | None = None    # numero (da 1) della rep corrente
        self.metrics = None
        self._index = 0
        self._ref: list[tuple[float, float]] = []
        self._drawing = False  # editor dei dischi attivo: il cerchio lo disegna lui
        self.ref_points: list[tuple[float, float]] = []
        p = panel
        p.scale_pick_requested.connect(self.start_scale_pick)
        p.scale_changed.connect(self.recompute)
        p.csv_requested.connect(self.export_csv)
        p.overlay_toggled.connect(lambda _on: self._draw())
        view.image_clicked.connect(self._on_click)
        graph.seek_requested.connect(self.seek_requested.emit)

    # --- video -------------------------------------------------------------------------
    def set_video(self, video: Path | None, info: VideoInfo | None) -> None:
        self.cancel()
        self.video, self.info = video, info
        self.traj = self.full = self.metrics = None
        self.ref_points = []
        self.view.set_bar(None)
        self.panel.set_metrics(None)
        self.panel.set_enabled(video is not None)
        self.panel.set_scale_text("")
        self.state_changed.emit()

    def on_frame(self, index: int, frame) -> None:
        self._index = index
        self.graph.set_position(index)
        self._draw()

    # --- scala sul video ---------------------------------------------------------------
    def start_scale_pick(self) -> None:
        if self.video is None:
            return
        self._ref = []
        self.view.set_bar(self._path(), self._current(), self._diameter(), [])
        self.view.set_picking(True, "scale")
        self.message.emit("Clicca il primo punto della lunghezza nota.")

    def cancel(self) -> None:
        if self.view.picking and self.view.pick_mode == "scale":
            self.view.set_picking(False)
            self._ref = []
            self._draw()

    def _on_click(self, x: float, y: float) -> None:
        if self.view.pick_mode != "scale":
            return
        self._ref.append((x, y))
        if len(self._ref) < 2:
            self.view.set_bar(self._path(), self._current(), self._diameter(), self._ref)
            self.message.emit("Clicca il secondo punto.")
            return
        self.ref_points = list(self._ref)
        self.cancel()
        self.panel.by_points.setChecked(True)
        self.recompute()

    # --- dischi disegnati --------------------------------------------------------------
    def set_manual(self, traj, full=None, rep: int | None = None) -> None:
        """Traiettorie dai dischi disegnati: `traj` della rep corrente, `full` di tutte (None = niente)."""
        self.traj, self.full, self.rep = traj, full, rep
        if traj is None:
            self.metrics = None
            self.panel.set_metrics(None)
            self.panel.set_scale_text("")
            self.state_changed.emit()
            self._draw()
            return
        self.recompute()

    def set_drawing(self, on: bool) -> None:
        self._drawing = on
        self._draw()

    # --- scala e metriche --------------------------------------------------------------
    def _scale(self) -> Scale | None:
        if self.traj is None:
            return None
        if self.panel.mode() == "plate":
            t = self.full or self.traj      # un solo video, una sola scala
            return from_sizes(t.size[t.valid], self.panel.mm_plate.value())
        if len(self.ref_points) == 2:
            return from_reference(*self.ref_points, self.panel.mm_ref.value(), "reference")
        return None

    def recompute(self) -> None:
        if self.traj is None:
            return
        try:
            scale = self._scale()
            if scale is None:
                self.metrics = None
                self.panel.set_scale_text("Segna i due punti sul video per avere la scala.")
            else:
                self.metrics = bar_metrics(self.traj, scale)
                self.panel.set_scale_text(f"Scala: {scale.mm_per_px:.2f} mm/pixel "
                                          f"({'diametro' if scale.method == 'plate' else 'due punti'}).")
        except ValueError as exc:
            self.metrics = None
            self.panel.set_scale_text(str(exc))
        self.panel.set_metrics(self.metrics)
        if self.metrics is not None:
            self.graph.set_data(self.metrics, self.info.fps)
            self.graph.set_position(self._index)
        self.state_changed.emit()
        self._draw()

    # --- disegno -----------------------------------------------------------------------
    def _path(self):
        return None if self.traj is None else self.traj.xy

    def _current(self):
        t = self.traj
        if t is None or self._index >= len(t.xy) or not t.valid[self._index]:
            return None
        return tuple(t.xy[self._index])

    def _diameter(self) -> float:
        t = self.traj
        if t is None or self._index >= len(t.size) or not np.isfinite(t.size[self._index]):
            return 0.0
        return float(t.size[self._index])

    def _draw(self) -> None:
        if not self.panel.show_overlay.isChecked() and not (self.view.picking and self.view.pick_mode == "scale"):
            self.view.set_bar(None)
            return
        if self.view.picking and self.view.pick_mode == "scale":
            self.view.set_bar(self._path(), self._current(), self._diameter(), self._ref)
        elif self.traj is None and not self.ref_points:
            self.view.set_bar(None)
        else:
            current = None if self._drawing else self._current()
            self.view.set_bar(self._path(), current, self._diameter(), self.ref_points
                              if self.panel.mode() == "points" else [])

    def export_csv(self) -> None:
        if self.metrics is None or self.video is None:
            self.message.emit("Vai dentro una rep con il disco disegnato e la scala.")
            return
        out = self.video.with_suffix(f".rep{self.rep}.bar.csv" if self.rep else ".bar.csv")
        write_bar_csv(out, self.metrics)
        self.message.emit(f"CSV salvato: {out.name}")

    def export_overlay(self):
        """(path, diametri, validi, punti di scala) per il video annotato, o None senza traiettoria."""
        t = self.full or self.traj
        if t is None:
            return None
        marks = self.ref_points if self.panel.mode() == "points" else []
        return t.xy, t.size, t.valid, list(marks)

    def has_graph(self) -> bool:
        return self.metrics is not None
