"""Stanza Confronto: due o piu' alzate (o rep) affiancate o sovrapposte, con un solo comando di riproduzione."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import QLabel, QSizePolicy, QSplitter, QVBoxLayout, QWidget

from kinemetra.compare import align_all, match_keys_all
from kinemetra.superpose import anchor, frames_at, n_steps
from kinemetra.ui.duel_balance import DuelBalance
from kinemetra.ui.duel_bar import DuelBar
from kinemetra.ui.duel_canvas import SkeletonCanvas
from kinemetra.ui.duel_clock import Clock
from kinemetra.ui.duel_draw import draw_overlay, draw_views
from kinemetra.ui.duel_fit import fit_box
from kinemetra.ui.duel_graphs import DuelGraphs
from kinemetra.ui.duel_grid import VideoGrid
from kinemetra.ui.duel_header import DuelHeader
from kinemetra.ui.duel_keys import keys_note, keys_popup
from kinemetra.ui.duel_loader import DuelLoader
from kinemetra.ui.duel_metrics import export_comparison
from kinemetra.ui.duel_picker import Choice
from kinemetra.ui.duel_skeleton import DuelSkeleton
from kinemetra.ui.duel_slider import mark_keys
from kinemetra.ui.duel_scale import DuelScale
from kinemetra.ui.duel_slot import DuelSlot
from kinemetra.ui.duel_trails import DuelTrails
from kinemetra.ui.duel_transport import add_transport
from kinemetra.ui.duel_videos import DuelVideos
from kinemetra.ui.overlay_style import OverlayStyle


class DuelRoom(DuelVideos, DuelBalance, QWidget):
    look_changed = Signal(object)        # video di lavoro di cui sono cambiati i segmenti mostrati
    keys_changed = Signal(object)        # video di lavoro di cui sono cambiati i punti chiave

    def __init__(self, params: Callable[[], dict], say: Callable[[str], None],
                 look: Callable[[], OverlayStyle] = OverlayStyle, parent=None) -> None:
        super().__init__(parent)
        self.params = params
        self.note = QLabel()                 # i messaggi stanno qui: la barra di stato e' nascosta
        self.note.setObjectName("Muted")
        self.note.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.say = lambda text: (self.note.setText(text), self.note.setToolTip(text), say(text))
        self.skeleton = DuelSkeleton(look, self.say, self)
        self.skeleton.changed.connect(self._skeleton_changed)
        self.bar = DuelBar(look, self.say, self)
        self.bar.changed.connect(self._bar_changed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clock = Clock(self)
        self.loader = DuelLoader(params, self)
        self.loader.loaded.connect(self._loaded)
        self.loader.failed.connect(self._failed)
        self.slots: list[DuelSlot] = []
        self.ref: DuelSlot | None = None                 # il riferimento delle differenze
        self.compared: list = []                         # (riquadro, alzata) confrontabili, il riferimento per primo
        self.drawn: list[DuelSlot] = []                  # scheletri sovrapposti, nell'ordine del disegno
        self.origins: dict = {}                          # riquadro -> caviglia di partenza
        self.room_for: dict = {}                         # fino a che scala arriva l'inquadratura
        self._choices: list[Choice] = []
        self._shown: dict[DuelSlot, int] = {}            # frame mostrato per riquadro
        self._timing = None                              # alzate coi punti chiave che allineano
        self._menu = None
        self._aligned = None

        head = DuelHeader()
        self.side_chip, self.over_chip, self.pct_chip, self.real_chip = (
            head.side_chip, head.over_chip, head.pct_chip, head.real_chip)
        self.keys_chip, self.size = head.keys_chip, DuelScale()
        self.size_chip = self.size.chip
        self.video_chip, self.far_chip, self.gonio_chip = head.video_chip, head.far_chip, head.gonio_chip
        self.skeleton_btn = head.skeleton_btn
        self.skeleton_btn.clicked.connect(lambda _c=False: self._skeleton_menu())
        self.trails = DuelTrails(self)
        self.trails.changed.connect(self._redraw)
        self.trail_btn = head.trail_btn
        self.trail_btn.clicked.connect(
            lambda _c=False: self.trails.popup(self.trail_btn.mapToGlobal(self.trail_btn.rect().bottomLeft())))
        self.bar.anchor = head.bar_btn
        head.bar_btn.clicked.connect(
            lambda _c=False: self.bar.popup(head.bar_btn.mapToGlobal(head.bar_btn.rect().bottomLeft())))

        head.add_btn.clicked.connect(lambda _c=False: self.add_video())
        self.grid = VideoGrid()
        self.canvas = SkeletonCanvas()
        self.canvas.clicked.connect(self._canvas_clicked)

        self.graphs = DuelGraphs()
        self.graphs.selection_changed.connect(self._redraw)
        self.graphs.keys_requested.connect(lambda: keys_popup(self))
        self.graphs.seek_requested.connect(self._jump)
        head.metrics_chip.toggled.connect(self.graphs.set_metrics_shown)
        self.graphs.metrics.export_requested.connect(self.export_csv)

        media = QWidget()
        ml = QVBoxLayout(media)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(3)
        ml.addWidget(self.grid, 3)
        ml.addWidget(self.canvas, 4)
        ml.addWidget(self.size)                          # scala, solo nei sovrapposti
        self.size.hide()
        add_transport(self, ml)
        self._layout = ml
        split = QSplitter(Qt.Orientation.Vertical)       # il bordo si trascina: piu' video o piu' grafici
        split.addWidget(media)
        split.addWidget(self.graphs)
        split.setHandleWidth(6)
        self._split = split
        self._dragged = False                    # bordo spostato a mano: non lo si tocca piu'
        split.splitterMoved.connect(lambda *_: setattr(self, "_dragged", True))
        self.graphs.height_changed.connect(self._rebalance)
        split.setChildrenCollapsible(False)
        split.setStretchFactor(0, 1)             # ingrandendo la finestra crescono i video
        split.setStretchFactor(1, 0)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 4)
        lay.setSpacing(4)
        lay.addLayout(head)
        lay.addWidget(split, 1)

        self.clock.moved.connect(self._on_step)
        self.clock.playing_changed.connect(self.transport.set_playing)
        self.side_chip.toggled.connect(lambda _on: self.refresh())
        self.pct_chip.toggled.connect(lambda _on: self.refresh())
        self.real_chip.toggled.connect(lambda _on: self.refresh())
        self.size.changed.connect(self._scale_changed)
        self.keys_chip.toggled.connect(lambda _on: self.refresh())
        self.video_chip.toggled.connect(lambda on: self._option("video", on))
        self.gonio_chip.toggled.connect(lambda on: self._option("gonio", on))
        self.far_chip.toggled.connect(lambda _on: self._redraw())
        self._add_slot()
        self._add_slot()
        self.ref = self.slots[0]
        self._relabel()
        self.refresh()

    @property
    def mode(self) -> str:
        """Come si allineano i tempi (per punti chiave solo se ne hanno tutti lo stesso numero)."""
        t = self._timing
        if self.keys_chip.isChecked() and t and t[0].keys and len({len(x.keys) for x in t}) == 1:
            return "keys"
        return "real" if self.real_chip.isChecked() else "linear"

    @property
    def overlaid(self) -> bool:
        return self.over_chip.isChecked()

    def _scale_changed(self) -> None:
        if not self.compared:
            return
        self._auto_scale()                                  # solo se «Auto»
        if any(self.size.of(s) > room for s, room in self.room_for.items()):     # uscirebbe dal riquadro
            fit_box(self)
        self._redraw()

    def _auto_scale(self) -> None:
        self.size.update_for(self.compared[0][1], dict(self.compared[1:]), self.say)

    def _skeleton_menu(self) -> None:
        videos = [(s.tag, s.path) for s in self.slots if s.path is not None]
        self.skeleton.show_parts(videos, self.skeleton_btn.mapToGlobal(self.skeleton_btn.rect().bottomLeft()))

    def _bar_changed(self) -> None:
        self.bar.check(self.slots)
        self._redraw()

    def _canvas_clicked(self, found: list, pos) -> None:
        self.skeleton.show_hits([(self.drawn[n].tag, self.drawn[n].path, kind, key) for n, kind, key in found], pos)

    def _skeleton_changed(self, video: Path) -> None:
        self._redraw()
        self.look_changed.emit(video)

    # --- stato -----------------------------------------------------------------------------
    def _loaded_slots(self) -> list:
        """(riquadro, alzata) con un video, il riferimento per primo."""
        found = [(s, s.lift()) for s in self.slots if s.full is not None]
        return sorted(found, key=lambda pair: pair[0] is not self.ref)

    def refresh(self) -> None:
        """Dopo un cambio di video, rep, riferimento o vista: inquadratura, orologio, grafico."""
        loaded = self._loaded_slots()
        over = self.overlaid and len(loaded) > 1
        self.compared, self._timing, self._aligned = [], None, None
        if len(loaded) > 1:
            try:
                self.origins = {s: anchor(lift) for s, lift in loaded}
                self.compared = loaded
                self.size.set_targets([(s, s.tag) for s, _ in loaded[1:]])
                self._auto_scale()
                fit_box(self)
                lifts = [lift for _, lift in loaded]
                self._timing = match_keys_all(lifts) if self.keys_chip.isChecked() else lifts
                if self.keys_chip.isChecked():
                    note = keys_note(lifts, [s.tag for s, _ in loaded])
                    if note:
                        self.say(note)
            except ValueError as exc:
                self.say(str(exc))
                self.compared, over = [], False
        for s in self.slots:
            s.pages.setVisible(not over)
            s.layer.setVisible(over)
        self.grid.set_compact(over)
        self._layout.setStretchFactor(self.grid, 0 if over else 3)
        self.canvas.setVisible(over)
        self.size.setVisible(over)
        self.video_chip.setVisible(not over)
        self.gonio_chip.setVisible(not over)
        self.skeleton_btn.setEnabled(bool(loaded))
        if not loaded:
            self.clock.setup(0, 0)
        else:
            base = self._timing or [lift for _, lift in loaded]
            durations = [x.duration for x in base]
            duration = max(durations) if self.mode == "real" else sum(durations) / len(durations)
            self.clock.setup(n_steps(*base, mode=self.mode), duration)
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, self.clock.n - 1))
        self.slider.setValue(self.clock.step)
        self.slider.blockSignals(False)
        mark_keys(self.slider, (self._timing, [lift for _, lift in self.compared]) if self.compared else None,
                  [s.color for s, _ in self.compared], self.mode, self.clock.n)
        self._plot()
        self._redraw()

    def _plot(self) -> None:
        self._aligned = None
        if self.compared:
            try:
                self._aligned = align_all(self._timing, self.mode)
            except ValueError as exc:                    # es. nessun angolo in comune
                self.say(str(exc))
        if self._aligned is None:
            self.graphs.set_data(None)
        else:
            self.graphs.set_data(self._aligned, [lift for _, lift in self.compared],
                                 [s.tag for s, _ in self.compared], [s.color for s, _ in self.compared])
            self.graphs.set_position(self.clock.pos)
        appeared = self.graphs.isHidden() and self._aligned is not None
        self.graphs.setVisible(self._aligned is not None)
        if appeared:
            QTimer.singleShot(0, self._balance)

    def export_csv(self) -> None:
        """Un CSV per ogni video confrontato col riferimento."""
        if self._aligned is None:
            return
        ref = self.compared[0][0]
        try:
            written = [export_comparison(al, (ref.path, ref.rep), (s.path, s.rep), (ref.tag, s.tag))
                       for al, (s, _) in zip(self._aligned, self.compared[1:])]
        except OSError as exc:
            self.say(f"CSV non salvato: {exc}")
            return
        self.say(f"CSV salvato: {written[0]}" if len(written) == 1 else
                 f"{len(written)} CSV salvati accanto al video di {ref.tag} ({written[0].parent})")

    def _option(self, name: str, on: bool) -> None:
        QSettings("Kinemetra", "Kinemetra").setValue(f"duel/{name}", on)
        self._redraw()

    def _jump(self, pos: float) -> None:
        self.clock.jump(round(pos * (self.clock.n - 1)))

    def _on_step(self, step: int) -> None:
        self.slider.blockSignals(True)
        if not self.slider.isSliderDown():       # mentre lo si tiene, resta sotto il mouse
            self.slider.setValue(step)
        self.slider.blockSignals(False)
        self.graphs.set_position(self.clock.pos)
        self._redraw()

    def current_frames(self) -> list[float | None]:
        """Il frame di ogni riquadro (None se e' vuoto)."""
        loaded = self._loaded_slots()
        if not loaded or self.clock.n < 1:
            return [None] * len(self.slots)
        base = self._timing or [lift for _, lift in loaded]
        at = dict(zip((s for s, _ in loaded), frames_at(*base, pos=self.clock.pos, mode=self.mode)))
        return [at.get(s) for s in self.slots]

    def _redraw(self) -> None:
        frames = self.current_frames()
        if all(f is None for f in frames):
            self.time.setText("—")
            return
        lifts = [s.lift() for s in self.slots]
        parts = [f"{s.tag} {(f - lift.start) / lift.fps:.2f} s" for s, lift, f in zip(self.slots, lifts, frames)
                 if lift is not None]
        pct = f"{self.clock.pos * 100:.0f} %  ·  " if self.mode != "real" else ""
        self.time.setText(pct + "  ".join(parts))
        self.time.setToolTip(self.time.text())
        if self.overlaid and self.compared:
            draw_overlay(self, frames)
        else:
            draw_views(self, lifts, frames)

    def close_videos(self) -> None:
        self.clock.pause()
        self.loader.close()
