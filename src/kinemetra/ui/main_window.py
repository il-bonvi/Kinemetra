"""Finestra principale: apertura, player, marcatori e taglio dei video."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QMainWindow, QMessageBox, QProgressBar,
                               QTabWidget, QVBoxLayout, QWidget)

from kinemetra.ingest import ingest, trim
from kinemetra.ui.analysis_controller import AnalysisController
from kinemetra.ui.analysis_panel import AnalysisPanel
from kinemetra.ui.appearance_panel import AppearancePanel
from kinemetra.ui.bar_controller import BarController
from kinemetra.ui.bar_graph import BarGraph
from kinemetra.ui.bar_panel import BarPanel
from kinemetra.ui.graph import AngleGraph
from kinemetra.ui.menus import build_menus
from kinemetra.ui.player import PlayerController
from kinemetra.ui.segment_panel import SegmentPanel
from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time
from kinemetra.ui.timeline import Timeline
from kinemetra.ui.transport import TransportBar
from kinemetra.ui.video_view import VideoView
from kinemetra.ui.workers import Worker

VIDEO_FILTER = "Video (*.mp4 *.mov *.m4v *.avi *.mkv *.mts *.mxf);;Tutti i file (*)"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Kinemetra")
        self.resize(1180, 720)
        self.player = PlayerController(self)
        self.segments = SegmentList()
        self.working: Path | None = None
        self.mark_in: int | None = None
        self.mark_out: int | None = None
        self._worker: Worker | None = None
        self._loop_on = False

        self.view, self.timeline = VideoView(), Timeline()
        self.transport, self.panel = TransportBar(), SegmentPanel()
        self.graph, self.analysis_panel = AngleGraph(), AnalysisPanel()
        self.graph.hide()
        self.bar_graph, self.bar_panel = BarGraph(), BarPanel()
        self.bar_graph.hide()
        tabs = QTabWidget()
        tabs.addTab(self.panel, "Tagli")
        tabs.addTab(self.analysis_panel, "Analisi")
        tabs.addTab(self.bar_panel, "Bilanciere")
        self.appearance = AppearancePanel()
        tabs.addTab(self.appearance, "Aspetto")
        self.appearance.changed.connect(lambda: self.view.set_style(self.appearance.style()))
        self.appearance.export_requested.connect(self.export_annotated)
        tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        tabs.setMinimumWidth(300)
        self.tabs = tabs
        left = QVBoxLayout()
        left.addWidget(self.view, 3)
        left.addWidget(self.graph, 1)
        left.addWidget(self.bar_graph, 1)
        left.addWidget(self.timeline)
        left.addWidget(self.transport)
        root = QHBoxLayout()
        root.addLayout(left, 1)
        root.addWidget(tabs)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setMaximumWidth(180)
        self.busy.hide()
        self.statusBar().addPermanentWidget(self.busy)
        self.analysis = AnalysisController(self.view, self.graph, self.analysis_panel, self._run, self)
        self.analysis.message.connect(self.statusBar().showMessage)
        self.analysis.seek_requested.connect(lambda i: (self.player.pause(), self.player.seek(i)))
        self.bar = BarController(self.view, self.bar_graph, self.bar_panel, self._run, self)
        self.bar.message.connect(self.statusBar().showMessage)
        self.bar.seek_requested.connect(lambda i: (self.player.pause(), self.player.seek(i)))
        self.bar.state_changed.connect(self._update_graphs)
        self.analysis.result_changed.connect(self._update_graphs)
        tabs.currentChanged.connect(lambda _i: self._update_graphs())
        build_menus(self)
        self._connect()
        self.statusBar().showMessage("Apri un video (Ctrl+O) o trascinalo qui.")

    # --- costruzione -------------------------------------------------------------------
    def _connect(self) -> None:
        p, tr, pn = self.player, self.transport, self.panel
        p.frame_changed.connect(self._on_frame)
        p.playing_changed.connect(tr.set_playing)
        p.playing_changed.connect(self.view.set_fast)
        tr.step.connect(p.step)
        tr.to_start.connect(lambda: (p.pause(), p.seek(0)))
        tr.to_end.connect(lambda: (p.pause(), p.seek(p.n_frames - 1)))
        tr.play_toggled.connect(p.toggle)
        tr.speed_changed.connect(p.set_speed)
        tr.view_changed.connect(self.view.set_view_mode)
        self.timeline.seek_requested.connect(lambda i: (p.pause(), p.seek(i)))
        self.graph.seek_requested.connect(lambda i: (p.pause(), p.seek(i)))
        self.view.file_dropped.connect(self.open_path)
        pn.set_in.connect(self.set_in)
        pn.set_out.connect(self.set_out)
        pn.add_requested.connect(self.add_segment)
        pn.remove_requested.connect(self.remove_segment)
        pn.export_requested.connect(self.export)
        pn.goto_requested.connect(self.edit_segment)

    # --- apertura ----------------------------------------------------------------------
    def open_dialog(self) -> None:
        cfg = QSettings("Kinemetra", "Kinemetra")
        path, _ = QFileDialog.getOpenFileName(self, "Apri video", str(cfg.value("last_dir", "")),
                                              VIDEO_FILTER)
        if path:
            cfg.setValue("last_dir", str(Path(path).parent))
            self.open_path(path)

    def open_path(self, path: str) -> None:
        if self._worker:
            return
        self.player.pause()
        def job(report):
            report(f"Preparo {Path(path).name} (conversione a fps costanti)…")
            return ingest(path)

        self._run(job, self._on_ingested)

    def _on_ingested(self, res) -> None:
        o = res.output
        self.working = Path(res.path)
        self.segments.clear()
        self.mark_in = self.mark_out = None
        self.player.loop = None
        self.player.load(self.working, o.fps, o.n_frames)
        self.analysis.set_video(self.working, o)
        self.bar.set_video(self.working, o)
        self.timeline.set_length(o.n_frames)
        self.panel.set_enabled(True)
        self._refresh()
        self.setWindowTitle(f"Kinemetra — {self.working.name}")
        state = "riutilizzato" if res.reused else "convertito"
        self.statusBar().showMessage(f"{self.working.name}: {o.width}x{o.height}, {o.fps:g} fps, "
                                     f"{o.n_frames} frame ({state}).")

    # --- stato -------------------------------------------------------------------------
    def _on_frame(self, i: int, frame) -> None:
        self.view.set_frame(frame)
        self.timeline.set_position(i)
        p = self.player
        self.transport.set_time(f"frame {i + 1}/{p.n_frames}   {format_time(i, p.fps)}")
        self.analysis.on_frame(i, frame)
        self.bar.on_frame(i, frame)

    def _update_graphs(self) -> None:
        """Un solo grafico alla volta, quello della scheda attiva."""
        on_bar = self.tabs.currentWidget() is self.bar_panel
        self.bar_graph.setVisible(on_bar and self.bar.has_graph())
        self.graph.setVisible(not on_bar and self.analysis.result is not None)

    def cancel_pick(self) -> None:
        self.analysis.cancel_pick()
        self.bar.cancel()

    def _refresh(self) -> None:
        p = self.player
        self.panel.set_marks(self.mark_in, self.mark_out, p.fps)
        self.panel.set_segments(self.segments, p.fps)
        self.timeline.set_marks(self.mark_in, self.mark_out)
        self.timeline.set_segments([(s.start, s.end) for s in self.segments])
        a, b = self.mark_in, self.mark_out
        p.loop = (a, b) if (self._loop_on and a is not None and b is not None and b > a) else None

    def toggle_loop(self) -> None:
        self._loop_on = not self._loop_on
        self._refresh()
        self.statusBar().showMessage("Ripetizione tra inizio e fine: "
                                     + ("attiva" if self.player.loop else
                                        "attiva dopo aver segnato inizio e fine" if self._loop_on else "spenta"))

    def _goto(self, frame: int | None) -> None:
        if frame is not None:
            self.player.pause()
            self.player.seek(frame)

    # --- tagli -------------------------------------------------------------------------
    def set_in(self) -> None:
        if not self.player.loaded:
            return
        self.mark_in = self.player.index
        if self.mark_out is not None and self.mark_out < self.mark_in:
            self.mark_out = None
        self._refresh()

    def set_out(self) -> None:
        if not self.player.loaded:
            return
        self.mark_out = self.player.index
        if self.mark_in is not None and self.mark_in > self.mark_out:
            self.mark_in = None
        self._refresh()

    def add_segment(self) -> None:
        if not self.player.loaded or self._worker:
            return
        start = 0 if self.mark_in is None else self.mark_in
        end = self.player.n_frames - 1 if self.mark_out is None else self.mark_out
        try:
            self.segments.add(start, end)
        except ValueError as exc:
            self.statusBar().showMessage(str(exc))
            return
        self.mark_in = self.mark_out = None
        self._refresh()
        self.statusBar().showMessage(f"Taglio aggiunto ({len(self.segments)} in elenco). "
                                     "Ctrl+E per esportare.")

    def open_compare(self) -> None:
        from kinemetra.ui.compare_window import open_from_main

        open_from_main(self)

    def export_annotated(self) -> None:
        from kinemetra.ui.annotated_export import run_export

        run_export(self)

    def open_segment_clip(self) -> None:
        """Apre il clip esportato del taglio selezionato (per analizzarlo)."""
        i = self.panel.selected()
        if 0 <= i < len(self.segments) and self.segments[i].output:
            self.open_path(str(self.segments[i].output))
        else:
            self.statusBar().showMessage("Seleziona un taglio gia' esportato.")

    def remove_segment(self, i: int) -> None:
        if 0 <= i < len(self.segments):
            self.segments.remove(i)
            self._refresh()

    def edit_segment(self, i: int) -> None:
        """Riporta marcatori e player su un taglio in elenco (per rivederlo o rifarlo)."""
        if 0 <= i < len(self.segments):
            s = self.segments[i]
            self.mark_in, self.mark_out = s.start, s.end
            self._refresh()
            self._goto(s.start)

    def export(self) -> None:
        pending = self.segments.pending()
        if not self.working or self._worker:
            return
        if not pending:
            self.statusBar().showMessage("Nessun taglio da esportare.")
            return
        src = self.working

        def job(report):
            out = []
            for k, s in enumerate(pending, 1):
                report(f"Esporto il taglio {k}/{len(pending)}…", (k - 1) / len(pending))
                out.append((s, trim(src, s.start, s.end)))
            return out

        self._run(job, self._on_exported)

    def _on_exported(self, results) -> None:
        for seg, path in results:
            seg.output = path
        self._refresh()
        self.statusBar().showMessage(f"{len(results)} clip salvati in {self.working.parent}.")

    # --- lavori in background ----------------------------------------------------------
    def _run(self, fn, on_done) -> None:
        w = Worker(fn, self)
        self._worker = w
        w.progress.connect(self._on_progress)
        w.done.connect(lambda r: (self._finish(), on_done(r)))
        w.failed.connect(lambda msg: (self._finish(), self._error(msg)))
        self.busy.setRange(0, 0)
        self.busy.show()
        w.start()

    def _on_progress(self, text: str, fraction: float) -> None:
        self.statusBar().showMessage(text)
        if fraction >= 0:
            self.busy.setRange(0, 100)
            self.busy.setValue(int(100 * min(1.0, fraction)))
        else:
            self.busy.setRange(0, 0)

    def _finish(self) -> None:
        self.busy.hide()
        w, self._worker = self._worker, None
        if w:
            w.wait()
            w.deleteLater()

    def _error(self, msg: str) -> None:
        self.statusBar().showMessage("Operazione non riuscita.")
        QMessageBox.warning(self, "Kinemetra", msg)

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            event.ignore()
            self.statusBar().showMessage("Attendi la fine dell'operazione in corso.")
            return
        self.player.close()
        super().closeEvent(event)
