"""Finestra principale: apertura, player, marcatori e taglio dei video."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QLabel, QMainWindow, QProgressBar, QVBoxLayout, QWidget

from kinemetra.ingest import ingest, trim
from kinemetra.ui import appearance_link as link
from kinemetra.ui import wheel_guard
from kinemetra.ui.analysis_controller import AnalysisController
from kinemetra.ui.analysis_panel import AnalysisPanel
from kinemetra.ui.reset_analysis import reset_analysis
from kinemetra.ui.appearance_panel import AppearancePanel
from kinemetra.ui.bar_controller import BarController
from kinemetra.ui.bar_graph import BarGraph
from kinemetra.ui.bar_panel import BarPanel
from kinemetra.ui.correct_controller import CorrectController
from kinemetra.ui.correct_panel import CorrectPanel
from kinemetra.ui.disc_controller import DiscController
from kinemetra.ui.command_palette import CommandPalette
from kinemetra.ui.quick_view import QuickView
from kinemetra.ui.turn_marks import JOINTS
from kinemetra.ui.video_overlays import ContextBar, Hud
from kinemetra.ui.duel_room import DuelRoom
from kinemetra.ui.duel_picker import Choice
from kinemetra.ui.disc_export import export_disc_dataset
from kinemetra.ui.editor_view import EditorView
from kinemetra.ui.fade_stack import FadeStack
from kinemetra.ui.graph import AngleGraph
from kinemetra.ui.import_bar import ImportBar
from kinemetra.ui.jobs import JobMixin
from kinemetra.ui.library_view import LibraryView
from kinemetra.ui import menus
from kinemetra.ui.kit import Button
from kinemetra.ui.menus import build_menus
from kinemetra.ui.player import PlayerController
from kinemetra.ui.rep_bar import RepBar
from kinemetra.ui.rep_controller import RepController
from kinemetra.ui.scroll import scrollable
from kinemetra.ui.cut_bar import CutBar
from kinemetra.ui.cut_controller import CutController
from kinemetra.ui.segment_panel import SegmentPanel
from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time
from kinemetra.ui.timeline import Timeline
from kinemetra.ui.transport import TransportBar
from kinemetra.ui.video_view import VideoView

VIDEO_FILTER = "Video (*.mp4 *.mov *.m4v *.avi *.mkv *.mts *.mxf);;Tutti i file (*)"


class MainWindow(JobMixin, QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Kinemetra")
        self.gate = None          # l'app lo imposta: gate(path, then) porta il video nel catalogo, poi chiama then(path)
        self.resize(1180, 720)
        wheel_guard.install()
        self.player = PlayerController(self)
        self.segments = SegmentList()
        self.working: Path | None = None
        self.mark_in: int | None = None
        self.mark_out: int | None = None
        self._worker: Worker | None = None
        self._loop_on = False

        self.view, self.timeline = VideoView(), Timeline()
        self.transport, self.panel = TransportBar(), SegmentPanel()
        self.cut_bar = CutBar(self.segments)
        self.graph, self.analysis_panel = AngleGraph(), AnalysisPanel()
        self.graph.hide()
        self.correct_panel = CorrectPanel()
        self.bar_graph, self.bar_panel = BarGraph(), BarPanel()
        self.bar_graph.hide()
        self.appearance = AppearancePanel()
        self.appearance.export_requested.connect(self.export_annotated)
        tools = [("cut", "Tagli", "Ctrl+1", self.panel, scrollable(self.panel)),
                 ("analysis", "Analisi", "Ctrl+2", self.analysis_panel, scrollable(self.analysis_panel)),
                 ("correct", "Correggi", "Ctrl+3", self.correct_panel, scrollable(self.correct_panel)),
                 ("barbell", "Bilanciere", "Ctrl+4", self.bar_panel, scrollable(self.bar_panel)),
                 ("appearance", "Aspetto", "Ctrl+5", self.appearance, self.appearance)]   # schede alte: scorrono
        rep_bar = RepBar()
        self.reps = RepController(self, rep_bar)
        self.editor = EditorView(self.view, self.graph, self.bar_graph, self.timeline, self.transport, tools,
                                 rep_bar, cut_bar=self.cut_bar)
        self.side = self.editor.side
        self.editor.topbar.export_btn.clicked.connect(lambda _c=False: self.export_annotated())
        self.library, self.import_bar = LibraryView(), ImportBar()
        self.duel = DuelRoom(self.analysis_panel.params, lambda t: self.statusBar().showMessage(t),
                             lambda: self.appearance.style())
        self.duel.look_changed.connect(self._look_changed)
        self.duel.keys_changed.connect(self._keys_changed)
        self.stack = FadeStack()                      # le stanze: Libreria, Editor, Confronto
        self.stack.addWidget(self.library)
        self.stack.addWidget(self.editor)
        self.stack.addWidget(self.duel)
        self.library.compare_requested.connect(self.show_duel)
        self.stack.setCurrentWidget(self.editor)
        self.editor_room = self.editor
        central = QWidget()
        col = QVBoxLayout(central)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)
        col.addWidget(self.stack, 1)
        col.addWidget(self.import_bar)                # in basso, sopra entrambe le stanze
        self.setCentralWidget(central)
        self.context_of = None                        # l'app lo imposta: percorso → «Atleta · data · alzata»
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setMaximumWidth(180)
        self.busy.hide()
        self.eta_label = QLabel()
        self.eta_label.setObjectName("Muted")
        self.eta_label.hide()
        self.statusBar().addPermanentWidget(self.eta_label)
        self.statusBar().addPermanentWidget(self.busy)
        self.stop_btn = Button("Interrompi", "secondary", tip="Interrompe l'operazione in corso")
        self.stop_btn.hide()
        self.stop_btn.clicked.connect(lambda _c=False: self.ask_stop())
        self.statusBar().addPermanentWidget(self.stop_btn)
        self.analysis = AnalysisController(self.view, self.graph, self.analysis_panel, self._run, self)
        self.analysis.message.connect(self.statusBar().showMessage)
        self.analysis.seek_requested.connect(lambda i: (self.player.pause(), self.player.seek(i)))
        self.analysis.style_source = self.appearance.style
        self.analysis_panel.reset_requested.connect(lambda: reset_analysis(self))
        link.connect_appearance(self)
        self.correct = CorrectController(self.view, self.correct_panel, self.analysis, self)
        self.correct.message.connect(self.statusBar().showMessage)
        self.correct.reviewed_changed.connect(self.timeline.set_reviewed)
        self.correct.seek_requested.connect(lambda i: (self.player.pause(), self.player.seek(i)))
        self.analysis.spans_source = lambda: [(r.start, r.end) for r in self.reps.reps]
        self.bar = BarController(self.view, self.bar_graph, self.bar_panel, self)
        self.bar.style_source = self.appearance.style
        self.appearance.changed.connect(self.bar.redraw)
        self.bar.message.connect(self.statusBar().showMessage)
        self.bar.seek_requested.connect(self.player.jump)         # clic sul grafico: non ferma
        self.bar.state_changed.connect(self._update_graphs)
        self.bar_panel.dataset_requested.connect(lambda: export_disc_dataset(self))
        self.bar_panel.graph_place_toggled.connect(lambda: self._place_bar_graph(not self.bar_below))
        self._place_bar_graph(QSettings("Kinemetra", "Kinemetra").value("bar_graph_below", "0") == "1")
        self.discs = DiscController(self.view, self.bar_panel.discs, self.bar, lambda: self.reps.reps, self)
        self.discs.message.connect(self.statusBar().showMessage)
        self.discs.marks_changed.connect(self.timeline.set_discs)
        self.view.discs.pressed.connect(lambda: self.player.pause())
        self.discs.seek_requested.connect(lambda i: (self.player.pause(), self.player.seek(i)))
        self.side.currentChanged.connect(
            lambda _i: self.current_panel() is self.bar_panel or self.discs.set_active(False))
        self.analysis.result_changed.connect(self._update_graphs)
        self.side.currentChanged.connect(lambda _i: self._update_graphs())
        self.side.currentChanged.connect(                 # con lo strumento Correggi aperto i punti si trascinano
            lambda _i: self.correct.set_editing(self.current_panel() is self.correct_panel))
        self.graph.curve_toggled.connect(self.analysis_panel.set_curve_visible)
        self.graph.curves_changed.connect(self.appearance.angle_toggles.set_curves)
        self.appearance.angle_toggled.connect(self.analysis_panel.set_curve_visible)
        self.show_graph = str(QSettings("Kinemetra", "Kinemetra").value("graph", "1")) == "1"
        self.appearance.graph_check.setChecked(self.show_graph)
        self.appearance.graph_toggled.connect(self._set_graph)
        self.palette = CommandPalette(self)
        self._setup_overlays()
        self.cuts = CutController(self, self.cut_bar)
        self.side.currentChanged.connect(lambda _i: self.cuts.set_mode())
        build_menus(self)
        menus.apply_room(self, False)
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
        self.timeline.seek_requested.connect(p.jump)
        self.graph.seek_requested.connect(p.jump)
        p.jumped.connect(self._refresh)                  # ciclo della rep in cui si e' saltati
        self.view.file_dropped.connect(self.open_path)
        pn.remove_requested.connect(self.remove_segment)
        pn.export_requested.connect(self.export)
        pn.goto_requested.connect(self.edit_segment)

    # --- apertura ----------------------------------------------------------------------
    def open_dialog(self) -> None:
        cfg = QSettings("Kinemetra", "Kinemetra")
        path, _ = QFileDialog.getOpenFileName(self, "Apri video", str(cfg.value("catalog_root", cfg.value("last_dir", ""))),
                                              VIDEO_FILTER)
        if path:
            cfg.setValue("last_dir", str(Path(path).parent))
            self.open_path(path)

    def current_panel(self) -> QWidget | None:
        """Il pannello dello strumento aperto, o None se il pannello laterale è chiuso."""
        return self.editor.current_panel()

    def show_panel(self, panel: QWidget) -> None:
        self.editor.show_tool(self.editor.panels.index(panel))

    def toggle_tool(self, i: int) -> None:
        self.editor.toggle_tool(i)

    def close_panel(self) -> None:
        self.side.close()

    def show_library(self) -> None:
        self.player.pause()
        self.duel.leave()
        self.library.refresh()
        self.statusBar().show()
        menus.apply_room(self, True)
        self.stack.fade_to(self.library)

    def show_editor(self) -> None:
        self.duel.leave()
        menus.apply_room(self, False)
        self.statusBar().show()
        self.stack.fade_to(self.editor_room)

    def go_home(self) -> None:
        """Il tasto Home: porta alla Libreria; se ci sei già non fa niente."""
        if self.stack.currentWidget() is not self.library:
            self.show_library()

    def back_to_video(self) -> None:
        """Dalla Libreria all'editor, se c'è un video aperto; altrimenti non fa niente."""
        if self.working and self.stack.currentWidget() is not self.editor_room:
            self.show_editor()

    def show_duel(self) -> None:
        """Stanza Confronto. Se si parte da un video analizzato, e' gia' scelto come A (con la sua rep)."""
        from_editor = self.stack.currentWidget() is self.editor_room and self.working is not None
        self.player.pause()
        menus.apply_room(self, True)
        self.stack.fade_to(self.duel)
        self.statusBar().setVisible(not self.busy.isHidden())    # vuota toglierebbe solo altezza ai video
        self.duel.enter(menus.duel_choices(self, Choice))
        if from_editor and self.analysis.result is not None:
            rep = self.reps.current if self.reps.current is not None else 0
            self.duel.load(self.duel.slots[0], str(self.working), rep)

    def _look_changed(self, video) -> None:
        """Il Confronto ha tolto o rimesso segmenti del video aperto: l'editor li rilegge."""
        if self.working is not None and Path(video) == Path(self.working):
            link.load_look(self)

    def _keys_changed(self, video) -> None:
        """Il Confronto ha messo punti chiave nel video aperto: l'editor li rilegge."""
        if self.working is not None and Path(video) == Path(self.working):
            self.reps.set_video(self.reps.video, self.player.n_frames)

    def toggle_fullscreen(self) -> None:
        self.showNormal() if self.isFullScreen() else self.showFullScreen()

    def toggle_library(self) -> None:
        (self.show_editor if self.stack.currentWidget() is self.library else self.show_library)()

    def open_path(self, path: str) -> None:
        if self._worker:
            return
        if self.gate is None:
            self._open_resolved(path)
        else:
            self.gate(path, self._open_resolved)       # fuori catalogo: prima la barra di importazione

    def _open_resolved(self, path: str) -> None:
        if self._worker:
            return
        self.show_editor()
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
        self.timeline.set_length(o.n_frames)          # prima: l'analisi ci disegna sopra i frame rivisti
        self.analysis.set_video(self.working, o)
        self.bar.set_video(self.working, o)
        self.discs.set_video(self.working, o)
        self.cut_bar.set_video(self.working, o.fps, o.n_frames)
        self.panel.set_enabled(True)
        warning = self.reps.set_video(self.working, o.n_frames)
        if self.cuts.active:
            self.transport.lock.hide()      # il lucchetto riguarda rep e chiavi, non i tagli
        self._refresh()
        self.setWindowTitle(f"Kinemetra — {self.working.name}")
        self.editor.topbar.set_context(self.context_of(str(self.working)) if self.context_of else self.working.name)
        link.load_look(self)          # per ultimo: un problema dell'aspetto non deve fermare l'apertura
        self.quick.reset()
        self.quick.show()
        self.quick.place()
        state = "riutilizzato" if res.reused else "convertito"
        self.statusBar().showMessage(f"{self.working.name}: {o.width}x{o.height}, {o.fps:g} fps, "
                                     f"{o.n_frames} frame ({state}).")
        if warning:
            self.statusBar().showMessage(warning)

    # --- stato -------------------------------------------------------------------------
    def _setup_overlays(self) -> None:
        self.hud, self.ctx_bar = Hud(self.view), ContextBar(self.view)
        self.hud.set_enabled_hud(str(QSettings("Kinemetra", "Kinemetra").value("hud", "1")) == "1")
        self._conf = self._pend = 0
        top = self.editor.topbar
        top.palette_clicked.connect(self.palette.open)
        top.primary_clicked.connect(self._primary)
        self.view.resized.connect(self.ctx_bar.place)
        self._setup_quick_view()
        self.ctx_bar.action.connect(self._ctx_action)
        self.correct.reviewed_changed.connect(self._on_reviewed)
        self.analysis.result_changed.connect(self._update_progress)
        self.side.currentChanged.connect(lambda _i: self._update_context_bar())
        self.view.zoom_changed.connect(lambda _z: self._update_hud())
        self.transport.speed_changed.connect(lambda _s: self._update_hud())
        self.transport.view_changed.connect(lambda _m: self._update_hud())
        self._update_progress()

    def _setup_quick_view(self) -> None:
        def saved() -> dict:
            st = self.appearance.style()
            return {"path": st.bar_path != "off", "disc": st.bar_disc, "trail": st.trail != "off",
                    "skeleton": self.analysis_panel.skeleton.isChecked(), "turns": False}

        def available() -> dict:
            pose, bar = self.analysis.analysis is not None, (self.bar.full or self.bar.traj) is not None
            return {"path": bar, "disc": bar, "skeleton": pose, "trail": pose, "turns": pose}

        def redraw() -> None:
            self.analysis.redraw_overlay()
            self.bar.redraw()

        quick = self.quick = QuickView(self.view, saved, available)
        self.analysis.quick = self.bar.quick = quick
        quick.add_joints({k: v[0] for k, v in JOINTS.items()}, self.analysis.turns.joints)
        quick.changed.connect(redraw)
        for signal in (self.appearance.changed, self.analysis_panel.skeleton.toggled,
                       self.analysis.result_changed, self.bar.state_changed):
            signal.connect(lambda *_: quick.sync())
        self.view.resized.connect(quick.place)
        self.view.turn_clicked.connect(lambda i: (self.player.pause(), self.player.seek(i)))

    def toggle_hud(self) -> None:
        on = not self.hud.shown_by_user
        QSettings("Kinemetra", "Kinemetra").setValue("hud", "1" if on else "0")
        self.hud.set_enabled_hud(on)

    def _update_hud(self) -> None:
        p = self.player
        if not self.working or not p.n_frames:
            self.hud.set_info("")
            self.hud.hide()
            return
        i = p.index if hasattr(p, "index") else 0
        self.hud.set_info(f"{format_time(i, p.fps)}  ·  frame {i + 1}/{p.n_frames}  ·  {self.player.speed:g}x"
                          f"  ·  {self.view.view_mode}"
                          + ("" if self.reps.current is None else f"  ·  rep {self.reps.current + 1}/{len(self.reps.reps)}"))
        self.hud.setVisible(self.hud.shown_by_user)

    def _on_reviewed(self, conf, pend) -> None:
        self._conf, self._pend = len(conf), len(pend)
        self._update_progress()
        self._update_context_bar()

    def _update_progress(self) -> None:
        self.editor.topbar.set_progress(bool(self.working), self.analysis.result is not None, self._conf, self._pend)

    def _update_context_bar(self) -> None:
        on = (self.current_panel() is self.correct_panel and self.correct.corr is not None
              and self.view.editor.enabled)
        self.ctx_bar.setVisible(on)
        if on:
            self.ctx_bar.place()

    def _ctx_action(self, key: str) -> None:
        c = self.correct
        {"confirm": c.confirm_toggle, "restore": c.restore_point, "interp": c.interpolate_prev,
         "undo": c.undo, "redo": c.redo}[key]()

    def _primary(self, key: str) -> None:
        if key == "analyze":
            self.show_panel(self.analysis_panel)
            self.analysis.analyze()
        elif key == "confirm":
            self.show_panel(self.correct_panel)
        elif key == "export":
            self.export_annotated()

    def _on_frame(self, i: int, frame) -> None:
        self.view.set_frame(frame)
        self.reps.on_frame(i)
        self._update_hud()
        self.timeline.set_position(i)
        self.cut_bar.set_position(i)
        p = self.player
        self.transport.set_time(f"frame {i + 1}/{p.n_frames}   {format_time(i, p.fps)}")
        self.analysis.on_frame(i, frame)
        self.correct.on_frame(i)
        self.bar.on_frame(i, frame)
        self.discs.on_frame(i)

    def _set_graph(self, on: bool) -> None:
        self.show_graph = on
        QSettings("Kinemetra", "Kinemetra").setValue("graph", "1" if on else "0")
        if self.appearance.graph_check.isChecked() != on:
            self.appearance.graph_check.setChecked(on)
        self._update_graphs()

    def toggle_graph(self) -> None:
        self._set_graph(not self.show_graph)

    def _place_bar_graph(self, below: bool) -> None:
        self.bar_below = below
        QSettings("Kinemetra", "Kinemetra").setValue("bar_graph_below", "1" if below else "0")
        self.editor.dock_bar_graph(self.bar_panel.graphs, below)
        self.bar_panel.move_graph.setText("Sposta qui nel pannello" if below else "Sposta sotto il video")
        self._update_graphs()

    def _update_graphs(self) -> None:
        """Un solo grafico sotto il video, quello della scheda attiva; h e v possono stare nel pannello."""
        on_bar = self.current_panel() is self.bar_panel
        has = self.bar.has_graph()
        self.bar_panel.graphs.setVisible(has)
        self.bar_graph.setVisible(has and (on_bar or not self.bar_below))
        self.graph.setVisible(not on_bar and self.analysis.result is not None and self.show_graph)

    def cancel_pick(self) -> None:
        """Esc: annulla una scelta in corso; se non ce n'è, chiude il pannello degli strumenti."""
        picking = self.view.picking
        self.analysis.cancel_pick()
        self.bar.cancel()
        if not picking:
            self.close_panel()

    def _refresh(self) -> None:
        p = self.player
        self.panel.set_segments(self.segments, p.fps, self.cut_bar.current)
        self.cut_bar.update()
        self.timeline.set_marks(self.mark_in, self.mark_out)
        self.timeline.set_segments([(s.start, s.end) for s in self.segments])
        a, b = self.mark_in, self.mark_out
        marked = (a, b) if (self._loop_on and a is not None and b is not None and b > a) else None
        i = self.cut_bar.current
        if self._loop_on and self.cuts.active and 0 <= i < len(self.segments):
            marked = (self.segments[i].start, self.segments[i].end)
        p.loop = self.reps.loop_range() or marked

    def toggle_loop(self) -> None:
        self._loop_on = not self._loop_on
        if self._loop_on:
            self.reps.set_loop(False)
        self._refresh()
        self.statusBar().showMessage("Ripetizione tra inizio e fine: "
                                     + ("attiva" if self._loop_on and self.player.loop else
                                        "attiva dopo aver segnato inizio e fine" if self._loop_on else "spenta"))

    def _goto(self, frame: int | None) -> None:
        if frame is not None:
            self.player.pause()
            self.player.seek(frame)

    # --- tagli -------------------------------------------------------------------------
    def set_in(self) -> None:
        if self.cuts.active:
            self.cuts.set_edge("start")
            return
        if not self.player.loaded or self.reps.blocked():
            return
        self.mark_in = self.player.index
        if self.mark_out is not None and self.mark_out < self.mark_in:
            self.mark_out = None
        self._refresh()

    def set_out(self) -> None:
        if self.cuts.active:
            self.cuts.set_edge("end")
            return
        if not self.player.loaded or self.reps.blocked():
            return
        self.mark_out = self.player.index
        if self.mark_in is not None and self.mark_in > self.mark_out:
            self.mark_in = None
        self._refresh()

    def add_segment(self) -> None:
        if not self.player.loaded or self._worker:
            return
        if self.cuts.active and self.mark_in is None and self.mark_out is None:
            self.cuts.new_cut()
            return
        start = 0 if self.mark_in is None else self.mark_in
        end = self.player.n_frames - 1 if self.mark_out is None else self.mark_out
        try:
            self.cut_bar.current = self.segments.add(start, end)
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
            self.player.pause()
            self.segments.remove(i)
            self.cut_bar.select(min(i, len(self.segments) - 1))
            self._refresh()

    def edit_segment(self, i: int) -> None:
        """Sceglie un taglio in elenco e porta il player sul suo inizio."""
        if 0 <= i < len(self.segments):
            self.cut_bar.select(i)
            self._refresh()
            self._goto(self.segments[i].start)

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

    def closeEvent(self, event) -> None:
        if self._worker and self._worker.isRunning():
            event.ignore()
            self.statusBar().showMessage("Attendi la fine dell'operazione in corso.")
            return
        self.player.close()
        self.cut_bar.release()
        self.duel.close_videos()
        super().closeEvent(event)
