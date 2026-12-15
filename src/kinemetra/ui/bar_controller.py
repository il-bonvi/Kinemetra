"""Collega interfaccia e flusso del bilanciere: rilevamento, scelta oggetto, scala, metriche."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from kinemetra.barbell import Scale, bar_metrics, build_trajectory
from kinemetra.barbell.hough import HoughBackend
from kinemetra.barbell.metrics import write_bar_csv
from kinemetra.barbell.run import detect_file
from kinemetra.barbell.scale import from_reference, from_sizes
from kinemetra.barbell.trajectory import pick
from kinemetra.ingest.probe import VideoInfo
from kinemetra.ui.bar_graph import BarGraph
from kinemetra.ui.bar_panel import BarPanel
from kinemetra.ui.video_view import VideoView


class BarController(QObject):
    message = Signal(str)
    seek_requested = Signal(int)
    state_changed = Signal()  # e' cambiata la presenza della traiettoria (per mostrare il grafico)

    def __init__(self, view: VideoView, graph: BarGraph, panel: BarPanel, run_job: Callable,
                 parent=None) -> None:
        super().__init__(parent)
        self.view, self.graph, self.panel, self._run_job = view, graph, panel, run_job
        self.video: Path | None = None
        self.info: VideoInfo | None = None
        self.backend = None  # per i test e per i modelli futuri; None = rilevatore provvisorio
        self.detections: list | None = None
        self.traj = None
        self.metrics = None
        self._frame = None
        self._index = 0
        self._dets_now: list = []
        self._ref: list[tuple[float, float]] = []
        self.ref_points: list[tuple[float, float]] = []
        p = panel
        p.detect_requested.connect(self.detect)
        p.pick_requested.connect(self.start_pick)
        p.scale_pick_requested.connect(self.start_scale_pick)
        p.scale_changed.connect(self.recompute)
        p.csv_requested.connect(self.export_csv)
        p.clear_requested.connect(self.clear_trajectory)
        p.overlay_toggled.connect(lambda _on: self._draw())
        view.image_clicked.connect(self._on_click)
        graph.seek_requested.connect(self.seek_requested.emit)

    # --- video -------------------------------------------------------------------------
    def set_video(self, video: Path | None, info: VideoInfo | None) -> None:
        self.cancel()
        self.video, self.info = video, info
        self.detections = self.traj = self.metrics = None
        self.ref_points = []
        self.view.set_bar(None)
        self.panel.set_metrics(None)
        self.panel.set_enabled(video is not None)
        self.panel.set_status("Premi «Rileva attrezzi» (Ctrl+B), poi scegli l'oggetto (B).")
        self.state_changed.emit()
        if video is not None:
            from kinemetra.barbell.store import load_detections

            self.detections = load_detections(video)
            if self.detections is not None:
                self.panel.set_status("Rilevamenti trovati accanto al video. Scegli l'oggetto (B).")

    def on_frame(self, index: int, frame) -> None:
        self._index, self._frame = index, frame
        self.graph.set_position(index)
        self._draw()

    # --- rilevamento -------------------------------------------------------------------
    def _backend(self):
        return self.backend if self.backend is not None else HoughBackend()

    def detect(self, force: bool = True) -> None:
        if self.video is None:
            return
        video, backend = self.video, self._backend()
        n = self.info.n_frames if self.info else 0

        def job(report):
            return detect_file(video, backend, force=force, progress=lambda i: i % 10 == 0 and report(
                f"Rilevo gli attrezzi {i + 1}/{n}…", (i + 1) / max(n, 1)))

        def done(per_frame):
            self.detections = per_frame
            found = sum(len(f) for f in per_frame)
            self.panel.set_status(f"Rilevati {found} oggetti in {len(per_frame)} frame "
                                  f"({backend.name}). Scegli l'oggetto (B).")
            self.message.emit("Rilevamento completato.")

        self._run_job(job, done)

    # --- scelta dell'oggetto -----------------------------------------------------------
    def start_pick(self) -> None:
        if self.view.picking and self.view.pick_mode == "bar":
            self.cancel()
            return
        if self.detections is None:
            self.message.emit("Prima rileva gli attrezzi (Ctrl+B).")
            return
        if self._index >= len(self.detections) or not self.detections[self._index]:
            self.message.emit("Nessun oggetto in questo frame: scegline un altro.")
            return
        self._dets_now = self.detections[self._index]
        self.view.set_boxes(np.array([d.box for d in self._dets_now]))
        self.view.set_picking(True, "bar")
        self.panel.set_picking(True)
        self.message.emit("Clicca sull'oggetto da seguire.")

    def start_scale_pick(self) -> None:
        if self.video is None:
            return
        self._ref = []
        self.view.set_bar(self._path(), self._current(), self._diameter(), [])
        self.view.set_picking(True, "scale")
        self.message.emit("Clicca il primo punto della lunghezza nota.")

    def cancel(self) -> None:
        if self.view.picking and self.view.pick_mode in ("bar", "scale"):
            self.view.set_picking(False)
            self.panel.set_picking(False)
            self._ref = []
            self._draw()

    def _on_click(self, x: float, y: float) -> None:
        mode = self.view.pick_mode
        if mode == "bar":
            try:
                d = pick(self._dets_now, (x, y))
            except ValueError as exc:
                self.message.emit(str(exc))
                return
            self.cancel()
            self._follow(d)
        elif mode == "scale":
            self._ref.append((x, y))
            if len(self._ref) < 2:
                self.view.set_bar(self._path(), self._current(), self._diameter(), self._ref)
                self.message.emit("Clicca il secondo punto.")
                return
            self.ref_points = list(self._ref)
            self.cancel()
            self.panel.by_points.setChecked(True)
            self.recompute()

    def _follow(self, d) -> None:
        try:
            self.traj = build_trajectory(self.detections, self._index, d.center, self.info.fps,
                                         label=d.label)
        except ValueError as exc:
            self.message.emit(str(exc))
            return
        self.panel.set_status(f"Oggetto «{d.label}» seguito dal frame {self._index + 1}: "
                              f"{int(self.traj.valid.sum())}/{len(self.traj.valid)} frame misurati.")
        self.recompute()

    def clear_trajectory(self) -> None:
        """Toglie l'oggetto seguito, la scala segnata e le metriche (i rilevamenti restano in cache)."""
        self.cancel()
        self.traj = self.metrics = None
        self.ref_points = []
        self.panel.set_metrics(None)
        self.panel.set_scale_text("")
        self.panel.set_status("Traiettoria cancellata. Scegli di nuovo l'oggetto (B).")
        self.state_changed.emit()
        self._draw()

    # --- scala e metriche --------------------------------------------------------------
    def _scale(self) -> Scale | None:
        if self.traj is None:
            return None
        if self.panel.mode() == "plate":
            return from_sizes(self.traj.size[self.traj.valid], self.panel.mm_plate.value())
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
            self.view.set_bar(self._path(), self._current(), self._diameter(), self.ref_points
                              if self.panel.mode() == "points" else [])

    def export_csv(self) -> None:
        if self.metrics is None or self.video is None:
            self.message.emit("Serve prima una traiettoria con la scala.")
            return
        out = self.video.with_suffix(".bar.csv")
        write_bar_csv(out, self.metrics)
        self.message.emit(f"CSV salvato: {out.name}")

    def export_overlay(self):
        """(path, diametri, validi, punti di scala) per il video annotato, o None senza traiettoria."""
        t = self.traj
        if t is None:
            return None
        marks = self.ref_points if self.panel.mode() == "points" else []
        return t.xy, t.size, t.valid, list(marks)

    def has_graph(self) -> bool:
        return self.metrics is not None
