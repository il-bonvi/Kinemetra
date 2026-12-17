"""Collega interfaccia e flusso di analisi: scelta atleta, tracking, posa, angoli."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from kinemetra import workflow as wf
from kinemetra.angles import load_preset
from kinemetra.device import label as device_label
from kinemetra.ingest.probe import VideoInfo
from kinemetra.pose.skeleton import NAMES
from kinemetra.ui.analysis_panel import AnalysisPanel
from kinemetra.ui.angle_overlay import AngleLabel
from kinemetra.ui.graph import AngleGraph
from kinemetra.ui.overlay_style import OverlayStyle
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
        p.params_changed.connect(self.recompute)
        p.visibility_changed.connect(self._on_visibility)
        p.goto_requested.connect(self.seek_requested.emit)
        p.skeleton_toggled.connect(lambda _on: self._draw_overlay())
        view.image_clicked.connect(self._on_click)

    # --- video -------------------------------------------------------------------------
    def set_video(self, video: Path | None, info: VideoInfo | None) -> None:
        self.cancel_pick()
        self.video, self.info = video, info
        self.analysis = self.result = self._click = None
        self.view.set_skeleton(None)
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

        def job(report):
            n, base = info.n_frames, 0.0
            if click is not None:
                wf.run_tracking(video, click, start, n_frames=n, detector=self.detector,
                                progress=lambda i: i % 10 == 0 and report(
                                    f"Tracking {i + 1}/{n}…", 0.5 * (i + 1) / n))
                base = 0.5
            if redo:
                wf.run_pose(video, info, mode=mode, backend=self.backend,
                            progress=lambda i: i % 10 == 0 and report(
                                f"Posa {i + 1}/{n}…", base + (1 - base) * (i + 1) / n))
            return wf.load_analysis(video, size, cutoff_hz=cutoff, filter_on=filt)

        def done(analysis):
            self._click = None
            self._set_analysis(analysis, (cutoff, filt), "Analisi completata.")

        self._run_job(job, done)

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
        keep = self.panel.visible_keys() if self.panel.table.rowCount() else None
        if keep is not None and not keep & set(r.values):
            keep = None
        self.panel.set_result(self.graph.colors(list(r.values)), wf.summarize(r), keep)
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

    def _on_visibility(self) -> None:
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
            st = replace(st, vertex_colors=self._vertex_colors(st))
        return st

    def angle_colors(self, st: OverlayStyle) -> dict[str, str]:
        """Colore di ogni angolo: quello scelto nella scheda Aspetto, altrimenti quello automatico."""
        base = self.graph.colors(list(self.result.values))
        base.update({k: c for k, c in st.angle_colors if k in base})
        return base

    def _vertex_colors(self, st: OverlayStyle) -> tuple:
        """Punto (vertice) -> colore dell'angolo spuntato che vi e' centrato."""
        colors, visible, out, mirror = self.angle_colors(st), self.panel.visible_keys(), {}, {}
        for key, (kind, idx, _ext) in self.result.anchors.items():
            if key in visible and kind in ("joint", "lines"):
                name = NAMES[idx[1] if kind == "joint" else idx[0]]
                out.setdefault(name, colors[key])
                if name[:2] in ("l_", "r_"):               # l'altro lato prende lo stesso colore
                    mirror.setdefault(("r_" if name[0] == "l" else "l_") + name[2:], colors[key])
        for name, c in mirror.items():
            out.setdefault(name, c)
        return tuple(out.items())

    def _draw_overlay(self) -> None:
        a = self.analysis
        self.view.set_style(self.style_at(self._index))
        if a is None or self._index >= a.n_frames:
            self.view.set_skeleton(None)
            self.view.set_angles([])
            return
        show = self.panel.skeleton.isChecked()
        self.view.set_skeleton(a.proc.points[self._index, :, :2] if show else None,
                               a.proc.unreliable[self._index])
        self.view.set_angles(self._angle_labels())

    def _angle_labels(self) -> list[AngleLabel]:
        """Valori e archi degli angoli spuntati nella tabella, al frame corrente."""
        if not self.panel.show_angles.isChecked():
            return []
        return self.labels_at(self._index)

    def labels_at(self, i: int) -> list[AngleLabel]:
        """Angoli spuntati nella tabella al frame `i`, senza quelli che usano punti nascosti
        (per parte o per lato) se lo stile lo chiede."""
        r, a = self.result, self.analysis
        if r is None or a is None or i >= a.n_frames:
            return []
        st = self.style_at(i)
        colors, visible = self.angle_colors(st), self.panel.visible_keys()
        out = []
        for key, (kind, idx, ext) in r.anchors.items():
            v = r.values[key][i]
            xy = a.proc.points[i, list(idx), :2]
            if key not in visible or key in st.hidden_angles or not np.isfinite(v) or not np.isfinite(xy).all():
                continue
            names = [NAMES[j] for j in idx]
            if any(st.hides_side(n) for n in names):
                continue
            if st.angles_follow_parts and st.angle_hidden(kind, names):
                continue
            unsure = bool(r.unreliable[key][i]) and st.uncertain != "normal"
            if st.far_look != "auto" and any(st.is_far(NAMES[j]) for j in idx):
                unsure = False                           # lato lontano: vale la scelta, non l'incertezza
            out.append(AngleLabel(kind, tuple(map(tuple, xy.tolist())), f"{v:.0f}°", colors[key], unsure, ext,
                                  float(v) if r.internal else None))
        return out

    def export_overlay(self):
        """Dati per il video annotato (scheletro e angoli), o None senza analisi."""
        from kinemetra.export.annotated import OverlayData

        a = self.analysis
        if a is None or self.result is None:
            return None
        return OverlayData(points=a.proc.points[:, :, :2], unreliable=a.proc.unreliable,
                           labels=self.labels_at, style_for=self.style_at)

    def export_csv(self) -> None:
        if self.result is None or self.video is None:
            return
        out = wf.write_csv(self.video.with_suffix(".angles.csv"), self.result, self.analysis.meta.fps)
        self.message.emit(f"CSV salvato: {out.name}")
