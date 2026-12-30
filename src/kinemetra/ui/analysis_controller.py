"""Collega interfaccia e flusso di analisi: scelta atleta, tracking, posa, angoli."""

from __future__ import annotations

import time

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor

from kinemetra import repair, workflow as wf
from kinemetra.analysis_run import run_track_and_pose
from kinemetra.angles import load_preset
from kinemetra.device import label as device_label
from kinemetra.ingest.probe import VideoInfo
from kinemetra.ui import analysis_labels as labels
from kinemetra.ui.analysis_panel import AnalysisPanel
from kinemetra.ui.angle_overlay import AngleLabel
from kinemetra.ui.graph import AngleGraph
from kinemetra.ui.overlay_style import OverlayStyle
from kinemetra.ui.trail_paint import video_trails
from kinemetra.ui.turn_marks import TurnMarks
from kinemetra.ui.video_view import VideoView


class AnalysisController(QObject):
    message = Signal(str)
    seek_requested = Signal(int)
    angle_keys = Signal(dict)  # id angolo -> colore automatico (per la scheda Aspetto)
    result_changed = Signal()  # e' cambiata la presenza dei risultati (grafico da mostrare)

    def __init__(self, view: VideoView, graph: AngleGraph, panel: AnalysisPanel,
                 run_job: Callable, parent=None) -> None:
        super().__init__(parent)
        self.view, self.graph, self.panel, self._run_job = view, graph, panel, run_job
        self.video: Path | None = None
        self.style_source = OverlayStyle   # chi fornisce l'aspetto scelto (la scheda Aspetto)
        self.quick = None                  # interruttori rapidi sul video (`QuickView`)
        self.turns = TurnMarks(view, graph)
        self.spans_source = list           # [(inizio, fine)] delle rep, per le scie
        self.info: VideoInfo | None = None
        self.analysis: wf.Analysis | None = None
        self.result = None
        self._used = (6.0, True)  # (taglio, filtro) con cui `analysis` e' stata elaborata
        self._frame = None
        self._index = 0
        self._boxes = np.empty((0, 4))
        self._click: tuple[float, float] | None = None
        self._start = 0
        self.detector = None  # per i test; None = rilevatore di rtmlib
        self.backend = None
        p = panel
        p.pick_requested.connect(self.start_pick)
        p.run_requested.connect(self.analyze)
        p.csv_requested.connect(self.export_csv)
        p.repair_requested.connect(self.repair_pose)
        p.undo_repair_requested.connect(self.undo_repair)
        p.params_changed.connect(self.recompute)
        p.visibility_changed.connect(self.redraw_curves)
        p.goto_requested.connect(self.seek_requested.emit)
        p.skeleton_toggled.connect(lambda _on: self._draw_overlay())
        view.image_clicked.connect(self._on_click)

    # --- video -------------------------------------------------------------------------
    def set_video(self, video: Path | None, info: VideoInfo | None) -> None:
        self.cancel_pick()
        self.video, self.info = video, info
        self.analysis = self.result = self._click = None
        self.view.set_skeleton(None)
        self.view.set_trails([])
        self.graph.setVisible(False)
        self.result_changed.emit()
        self.panel.set_result({}, {})
        self.panel.set_enabled(video is not None)
        if video is not None and wf.has_analysis(video):
            self._load("Analisi trovata accanto al video.")
        else:
            self.panel.set_status("Scegli l'atleta (A) e premi Analizza (Ctrl+R).")

    def on_frame(self, index: int, frame) -> None:
        self._index, self._frame = index, frame
        self.graph.set_position(index)
        self._draw_overlay()
        if self.result is not None:
            self.panel.set_current({k: (float(v[index]), bool(self.result.unreliable[k][index]))
                                    for k, v in self.result.values.items()})

    # --- scelta atleta -----------------------------------------------------------------
    def start_pick(self) -> None:
        if self._frame is None:
            return
        frame, index = self._frame, self._index
        self.message.emit("Cerco le persone nel frame (la prima volta scarica il modello)…")

        def job(_report):
            return wf.detect_people(frame, self.detector)

        def done(boxes):
            if len(boxes) == 0:
                self.message.emit("Nessuna persona rilevata in questo frame: scegline un altro.")
                return
            self._boxes, self._start = boxes, index
            self.view.set_boxes(boxes)
            self.view.set_picking(True)
            self.panel.set_picking(True)
            self.message.emit("Clicca sull'atleta.")

        self._run_job(job, done)

    def cancel_pick(self) -> None:
        if self.view.picking and self.view.pick_mode == "athlete":
            self.view.set_picking(False)
            self.panel.set_picking(False)

    def _on_click(self, x: float, y: float) -> None:
        if self.view.pick_mode != "athlete":
            return
        try:
            wf.pick_athlete(self._boxes, (x, y))
        except ValueError as exc:
            self.message.emit(str(exc))
            return
        self._click = (x, y)
        self.cancel_pick()
        resume = " Il tracking riprende da qui." if wf.has_analysis(self.video) else ""
        self.panel.set_status(f"Atleta scelto al frame {self._start + 1}.{resume} "
                              "Premi Analizza (Ctrl+R).")
        self.message.emit("Atleta scelto.")

    # --- analisi -----------------------------------------------------------------------
    def analyze(self) -> None:
        if self.video is None or self.info is None:
            return
        video, info, click, start = self.video, self.info, self._click, self._start
        if click is None and not wf.has_analysis(video):
            self.message.emit("Prima scegli l'atleta (A).")
            return
        size = (info.width, info.height)
        cutoff, filt = self.panel.cutoff.value(), self.panel.filter_on.isChecked()
        mode = self.panel.model.currentData()
        redo = click is not None or (self.backend is None and wf.pose_is_stale(video, mode))  # nuovo modello: rifà la posa

        if redo:
            self.message.emit(f"Analisi ({self.panel.model.currentText()}) su {device_label()}.")

        auto = redo and self.panel.auto_repair.isChecked()
        fixed = [0, 0]                         # frame riparati, di cui interpolati
        static, began = self.panel.static.isChecked(), time.perf_counter()

        used = []                              # True: riquadro fisso

        def job(report):
            n = info.n_frames
            if redo:
                repair.forget(video)           # le copie di una riparazione precedente non valgono più
            if click is not None and static:
                report("Cerco l'atleta…")
            if click is not None:              # scelta (o ripresa) dell'atleta: tracking e posa in un solo passaggio
                run_track_and_pose(video, info, click, start, mode=mode, detector=self.detector,
                                   backend=self.backend, static=static, on_mode=used.append, progress=lambda i: i % 10 == 0 and report(
                                       f"Analisi {i + 1}/{n}…", (i + 1) / n))
            elif redo:                         # solo un modello diverso: nuova posa sui riquadri già salvati
                wf.run_pose(video, info, mode=mode, backend=self.backend,
                            progress=lambda i: i % 10 == 0 and report(f"Posa {i + 1}/{n}…", (i + 1) / n))
            if auto:
                try:
                    fixed[:] = repair.repair(video, self.backend, mode, progress=lambda i: report(
                        f"Riparazione {i + 1}/{n}…", (i + 1) / n))
                except ValueError:
                    pass                       # nessun frame affidabile: resta l'analisi così com'è
            return wf.load_analysis(video, size, cutoff_hz=cutoff, filter_on=filt)

        def done(analysis):
            self._click = None
            text = "Analisi completata."
            if fixed[0]:
                text += f" Riparati {fixed[0]} frame, di cui {fixed[1]} interpolati (stime)."
            if used:
                text += " Riquadro fisso." if used[0] else " Rilevatore su ogni frame."
            text += f" Tempo: {time.perf_counter() - began:.0f} s."
            self._set_analysis(analysis, (cutoff, filt), text)

        self._run_job(job, done)

    def repair_pose(self) -> None:
        if self.analysis is None or self.video is None:
            self.message.emit("Prima analizza il video.")
            return
        video, n, mode = self.video, self.info.n_frames, self.panel.model.currentData()

        def job(report):
            return repair.repair(video, self.backend, mode,
                                 progress=lambda i: report(f"Riparazione {i + 1}/{n}…", (i + 1) / n))

        def done(counts):
            if not counts[0]:
                self.message.emit("Nessun frame da riparare.")
                return
            self.refresh_points()
            self.message.emit(f"Riparati {counts[0]} frame, di cui {counts[1]} interpolati (stime).")

        self._run_job(job, done)

    def undo_repair(self) -> None:
        if self.video is None or not repair.undo(self.video):
            self.message.emit("Nessuna riparazione da annullare.")
            return
        self.refresh_points()
        self.message.emit("Riparazione annullata.")

    def _load(self, text: str) -> None:
        p = self.panel.params()
        try:
            a = wf.load_analysis(self.video, (self.info.width, self.info.height),
                                 cutoff_hz=p["cutoff"], filter_on=p["filter_on"])
        except (ValueError, OSError, KeyError) as exc:
            self.panel.set_status(f"Analisi esistente non leggibile: {exc}")
            return
        self._set_analysis(a, (p["cutoff"], p["filter_on"]), text)

    def _set_analysis(self, a: wf.Analysis, used: tuple[float, bool], text: str) -> None:
        self.analysis, self._used = a, used
        self.recompute()
        self.message.emit(f"{text} Modello: {a.meta.model}.")

    def refresh_points(self) -> None:
        """Rilegge punti e correzioni salvati e ricalcola tutto (dopo una correzione manuale)."""
        if self.video is None or self.info is None or self.analysis is None:
            return
        p = self.panel.params()
        self.analysis = wf.load_analysis(self.video, (self.info.width, self.info.height),
                                         cutoff_hz=p["cutoff"], filter_on=p["filter_on"])
        self._used = (p["cutoff"], p["filter_on"])
        self.recompute()

    def recompute(self) -> None:
        """Ricalcola gli angoli con le opzioni del pannello (istantaneo)."""
        if self.analysis is None:
            return
        p = self.panel.params()
        try:
            if (p["cutoff"], p["filter_on"]) != self._used:
                self.analysis = wf.load_analysis(self.video, (self.info.width, self.info.height),
                                                 cutoff_hz=p["cutoff"], filter_on=p["filter_on"])
                self._used = (p["cutoff"], p["filter_on"])
            self.result = wf.angles_for(self.analysis, load_preset(p["preset"]), side=p["side"],
                                        facing=p["facing"], internal=p["internal"])
        except ValueError as exc:
            self.result = None
            self.panel.set_result({}, {})
            self.graph.setVisible(False)
            self.angle_keys.emit({})
            self.result_changed.emit()
            self.panel.set_status(str(exc))
            return
        a, r = self.analysis, self.result
        side = {"left": "sinistro", "right": "destro"}[a.proc.side]
        face = {1: "destra", -1: "sinistra"}[r.facing]
        conv = "interno (180° = estensione)" if r.internal else "clinico (0° = estensione)"
        self.panel.set_status(f"Lato vicino: {side} · atleta rivolto a {face} · angoli {conv}. "
                              "Angoli 2D nel piano dell'immagine.")
        self.panel.set_result(self.graph.colors(list(r.values)), wf.summarize(r), r.values)
        self.graph.setVisible(True)
        self.angle_keys.emit(self.graph.colors(list(r.values)))
        self.result_changed.emit()
        self._redraw_graph()
        self.on_frame(self._index, self._frame)

    def _redraw_graph(self) -> None:
        if self.result is not None:
            self.graph.set_data(self.result.values, self.result.unreliable, self.analysis.meta.fps,
                                self.panel.visible_keys())
            self.graph.set_position(self._index)

    def redraw_curves(self) -> None:
        """Ridisegna grafico e angoli sul video (cambiate le curve accese)."""
        self._redraw_graph()
        self._draw_overlay()

    def redraw_overlay(self) -> None:
        """Ridisegna scheletro e angoli (cambiato l'aspetto o i frame in cui si vede il lato lontano)."""
        self._draw_overlay()

    def style_at(self, i: int) -> OverlayStyle:
        """Aspetto scelto, risolto per il frame `i` (lato lontano solo negli intervalli);
        con i punti "come gli angoli" porta con se' il colore dell'angolo di ogni articolazione."""
        near = self.analysis.proc.side if self.analysis is not None else None
        st = self.style_source().at_frame(i, near)
        if st.point_mode == "angle" and self.result is not None:
            st = replace(st, vertex_colors=labels.vertex_colors(self, st))
        return st

    def angle_colors(self, st: OverlayStyle) -> dict[str, str]:
        return labels.angle_colors(self, st)

    def _draw_overlay(self) -> None:
        a = self.analysis
        self.view.set_style(self.style_at(self._index))
        if a is None or self._index >= a.n_frames:
            self.view.set_skeleton(None)
            self.view.set_angles([])
            self.view.set_trails([])
            self.turns.update(None, [], 0, False)
            return
        self.turns.update(a, self.spans_source(), self._index,
                          self.quick is not None and self.quick.show_item("turns", False))
        st = self.view.style if self.quick is None else self.quick.apply(self.view.style)
        self.view.set_trails(video_trails(a.proc.points, a.proc.unreliable, a.proc.side, self.spans_source(),
                                          self._index, st), QColor(*st.line_color(f"{a.proc.side[0]}_knee")))
        show = self.panel.skeleton.isChecked()
        if self.quick is not None:
            show = self.quick.show_item("skeleton", show)
        self.view.set_skeleton(a.proc.points[self._index, :, :2] if show else None,
                               a.proc.unreliable[self._index])
        self.view.set_angles(self._angle_labels())

    def _angle_labels(self) -> list[AngleLabel]:
        """Valori e archi degli angoli spuntati nella tabella, al frame corrente."""
        if not self.panel.show_angles.isChecked():
            return []
        return self.labels_at(self._index)

    def labels_at(self, i: int) -> list[AngleLabel]:
        return labels.labels_at(self, i)

    def export_overlay(self):
        """Dati per il video annotato (scheletro e angoli), o None senza analisi."""
        from kinemetra.export.annotated import OverlayData

        a = self.analysis
        if a is None or self.result is None:
            return None
        return OverlayData(points=a.proc.points[:, :, :2], unreliable=a.proc.unreliable, side=a.proc.side,
                           labels=self.labels_at, style_for=self.style_at)

    def export_csv(self) -> None:
        if self.result is None or self.video is None:
            return
        out = wf.write_csv(self.video.with_suffix(".angles.csv"), self.result, self.analysis.meta.fps)
        self.message.emit(f"CSV salvato: {out.name}")
