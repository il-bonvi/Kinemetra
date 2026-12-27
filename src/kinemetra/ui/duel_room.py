"""Stanza Confronto: due alzate (o due rep) affiancate o sovrapposte (o tutta una serie), con un solo comando di riproduzione."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import numpy as np
from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSizePolicy, QSplitter, QVBoxLayout, QWidget

from kinemetra.compare import align, match_keys
from kinemetra.superpose import anchor, frames_at, n_steps, superpose
from kinemetra.ui.duel_bar import DuelBar, place
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B
from kinemetra.ui.duel_canvas import SkeletonCanvas
from kinemetra.ui.duel_clock import Clock
from kinemetra.ui.duel_draw import draw_overlay, draw_views
from kinemetra.ui.duel_graphs import DuelGraphs
from kinemetra.ui.duel_header import DuelHeader, chip
from kinemetra.ui.duel_keys import keys_note, keys_popup
from kinemetra.ui.duel_loader import DuelLoader
from kinemetra.ui.duel_metrics import export_comparison
from kinemetra.ui.duel_picker import Choice
from kinemetra.ui.duel_skeleton import DuelSkeleton
from kinemetra.ui.duel_slider import KeySlider, mark_keys
from kinemetra.ui.duel_scale import DuelScale
from kinemetra.ui.duel_series import SeriesView, rep_lifts, show_series
from kinemetra.ui.duel_slot import DuelSlot
from kinemetra.ui.duel_trails import DuelTrails
from kinemetra.ui.overlay_style import OverlayStyle
from kinemetra.ui.transport import TransportBar


class DuelRoom(QWidget):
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
        self.slots = (DuelSlot("A", COLOR_A), DuelSlot("B", COLOR_B))
        self._shown: dict[DuelSlot, int] = {}            # frame mostrato per lato
        self._origins: list = [None, None]
        self._pair = None                                # (alzata A, alzata B) confrontabili
        self._menu = None
        self._room_for = 1.0                             # fino a che scala di B arriva l'inquadratura
        self._aligned = None

        head = DuelHeader()
        self.side_chip, self.over_chip, self.pct_chip, self.real_chip = (
            head.side_chip, head.over_chip, head.pct_chip, head.real_chip)
        self.series_chip = head.series_chip
        self.keys_chip, self.size = head.keys_chip, DuelScale()
        self.series = SeriesView()
        self.series.hide()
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

        self.slot_split = QSplitter(Qt.Orientation.Horizontal)
        for s in self.slots:
            self.slot_split.addWidget(s)
        self.canvas = SkeletonCanvas()
        self.canvas.clicked.connect(self._canvas_clicked)

        self.slider = KeySlider()
        self.slider.valueChanged.connect(self._slid)
        self.transport = TransportBar()                  # gli stessi comandi del video normale
        self.transport.hide_view()
        self.transport.step.connect(self.clock.move)
        self.transport.to_start.connect(lambda: self.clock.move(-self.clock.n))
        self.transport.to_end.connect(lambda: self.clock.move(self.clock.n))
        self.transport.play_toggled.connect(self.clock.toggle)
        self.transport.speed_changed.connect(self.clock.set_speed)
        self.loop_chip = chip("Ripeti", "L", True)
        self.loop_chip.toggled.connect(lambda on: setattr(self.clock, "loop", on))
        self.graphs = DuelGraphs()
        self.graphs.selection_changed.connect(self._redraw)
        self.series.toggled.connect(self._series_angle)
        self.graphs.keys_requested.connect(lambda: keys_popup(self))
        self.graphs.seek_requested.connect(self._jump)
        head.metrics_chip.toggled.connect(self.graphs.set_metrics_shown)
        self.graphs.metrics.export_requested.connect(self.export_csv)

        media = QWidget()
        ml = QVBoxLayout(media)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.setSpacing(3)
        ml.addWidget(self.slot_split, 3)
        ml.addWidget(self.canvas, 4)
        ml.addWidget(self.series, 5)
        ml.addWidget(self.size)                          # scala di B, solo nei sovrapposti
        self.size.hide()
        ml.addWidget(self.slider)
        bar = QHBoxLayout()
        self.time = QLabel("—")
        bar.addWidget(self.transport)
        bar.addWidget(self.note, 1)
        bar.addWidget(self.time)
        bar.addWidget(self.loop_chip)
        ml.addLayout(bar)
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
        self.series_hides = (self.real_chip, self.pct_chip, self.keys_chip, head.skeleton_btn, head.bar_btn,
                             head.trail_btn, head.metrics_chip, head.gonio_chip, head.video_chip, head.far_chip)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 4)
        lay.setSpacing(4)
        lay.addLayout(head)
        lay.addWidget(split, 1)

        self.clock.moved.connect(self._on_step)
        self.clock.playing_changed.connect(self.transport.set_playing)
        for s in self.slots:
            self.clock.playing_changed.connect(s.view.set_fast)    # in riproduzione, ridimensionamento veloce
        for s in self.slots:
            s.chosen.connect(lambda path, slot=s: self.load(slot, path))
            s.changed.connect(self.refresh)
            s.view.element_clicked.connect(
                lambda kind, key, pos, slot=s: self.skeleton.show_hits([(slot.tag, slot.path, kind, key)], pos))
        self.side_chip.toggled.connect(lambda _on: self.refresh())
        self.series_chip.toggled.connect(lambda _on: self.refresh())
        self.pct_chip.toggled.connect(lambda _on: self.refresh())
        self.real_chip.toggled.connect(lambda _on: self.refresh())
        self.size.changed.connect(self._scale_changed)
        self.keys_chip.toggled.connect(lambda _on: self.refresh())
        self.video_chip.toggled.connect(lambda on: self._option("video", on))
        self.gonio_chip.toggled.connect(lambda on: self._option("gonio", on))
        self.far_chip.toggled.connect(lambda _on: self._redraw())
        for keys, fn in (("J", lambda: self.clock.move(-1)),
                         ("[", lambda: self.transport.set_speed_index(-1)),
                         ("]", lambda: self.transport.set_speed_index(1)), ("L", self.loop_chip.toggle),
                         ("Space", self.clock.toggle), ("Left", lambda: self.clock.move(-1)),
                         ("Right", lambda: self.clock.move(1)), ("Shift+Left", lambda: self.clock.move(-10)),
                         ("Shift+Right", lambda: self.clock.move(10)), ("Home", lambda: self.clock.move(-self.clock.n)),
                         ("End", lambda: self.clock.move(self.clock.n))):
            QShortcut(QKeySequence(keys), self, activated=fn,
                      context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.refresh()

    @property
    def mode(self) -> str:
        """Come si allineano i tempi (per punti chiave solo se A e B ne hanno lo stesso numero)."""
        if self.keys_chip.isChecked() and self._timing is not None and self._timing[0].keys:
            return "keys"
        return "real" if self.real_chip.isChecked() else "linear"

    @property
    def overlaid(self) -> bool:
        return self.over_chip.isChecked()

    # --- caricamento -----------------------------------------------------------------------
    def enter(self, choices: list[Choice]) -> None:
        """All'ingresso: elenco aggiornato e video gia' scelti riletti (rep e correzioni possono essere cambiate)."""
        self.skeleton.looks.forget()                              # nell'editor possono essere cambiati
        for s in self.slots:
            source, rep = s.source, s.rep
            s.set_choices(choices)
            if source:
                self.load(s, source, rep)
        self.setFocus()

    def leave(self) -> None:
        self.clock.pause()

    def load(self, slot: DuelSlot, path: str, rep: int | None = 0) -> None:
        self.clock.pause()
        self.say(f"Carico {Path(path).name}…")
        self.loader.load(slot, path, rep)

    def _loaded(self, slot: DuelSlot, path: str, lift, working: Path, reps, rep) -> None:
        self.say("")
        title = slot.titles.get(path, Path(path).stem)
        lift.label = f"{slot.tag}: {title}"
        if slot is self.slots[1] and slot.source != path:
            self.size.reset()
        self._shown.pop(slot, None)
        slot.set_loaded(path, title, lift, working, reps, rep)
        other = self.slots[1]
        if slot is self.slots[0] and other.full is None:
            picked = next((c for c in other.picker.choices if c.path == path), None)
            if picked is not None:
                other.picker.suggest_lift(picked.lift)

    def _failed(self, slot: DuelSlot, message: str) -> None:
        slot.show_picker()
        self.say(message)

    @property
    def _scale(self) -> float:
        return self.size.value

    def _fit(self, a, b) -> None:
        """Inquadratura dei sovrapposti, con margine: muovendo la scala la vista resta ferma."""
        self._room_for = max(self._scale * 1.05, 1.3) if self.overlaid else 1.0
        x0, x1, y0, y1 = superpose(a, b, "linear", self._room_for).box()
        for n, (slot, lift) in enumerate(zip(self.slots, (a, b))):     # il bilanciere non deve uscire
            if slot.track is None:
                continue
            flip = n == 1 and a.facing * b.facing < 0
            moved = place((slot.track.xy[lift.start:lift.end + 1], None, (0.0, 0.0, 0.0), None), self._origins[n], flip,
                          self._room_for if n == 1 else 1.0)[0]
            moved = moved[np.isfinite(moved).all(axis=1)]
            if len(moved):
                x0, y0 = min(x0, moved[:, 0].min()), min(y0, moved[:, 1].min())
                x1, y1 = max(x1, moved[:, 0].max()), max(y1, moved[:, 1].max())
        self.canvas.set_box((float(x0), float(x1), float(y0), float(y1)))

    def _scale_changed(self) -> None:
        if self._pair is None:
            return
        self.size.update_for(*self._pair, self.say)        # solo se «Auto»
        if self._scale > self._room_for:                  # B uscirebbe dal riquadro
            self._fit(*self._pair)
        self._redraw()

    def _skeleton_menu(self) -> None:
        videos = [(s.tag, s.path) for s in self.slots if s.path is not None]
        self.skeleton.show_parts(videos, self.skeleton_btn.mapToGlobal(self.skeleton_btn.rect().bottomLeft()))

    def _bar_changed(self) -> None:
        self.bar.check(self.slots)
        self._redraw()

    def _canvas_clicked(self, found: list, pos) -> None:
        shown = [s for s, lift in zip(self.slots, self._pair or ()) if lift is not None]
        self.skeleton.show_hits([(shown[n].tag, shown[n].path, kind, key) for n, kind, key in found], pos)

    def _skeleton_changed(self, video: Path) -> None:
        self._redraw()
        self.look_changed.emit(video)

    # --- stato -----------------------------------------------------------------------------
    def refresh(self) -> None:
        """Dopo un cambio di video, rep o vista: coppia, inquadratura, orologio, grafico."""
        series = self.series_chip.isChecked()
        show_series(self, series)
        if series:
            self._refresh_series()
            return
        a, b = (s.lift() for s in self.slots)
        over = self.overlaid and a is not None and b is not None
        self._pair = self._timing = self._aligned = None
        if a is not None and b is not None:
            try:
                self._origins = [anchor(a), anchor(b)]
                self.size.update_for(a, b, self.say)
                self._fit(a, b)
                self._pair = (a, b)
                self._timing = match_keys(a, b) if self.keys_chip.isChecked() else self._pair
                if self.keys_chip.isChecked() and keys_note(a, b):
                    self.say(keys_note(a, b))
            except ValueError as exc:
                self.say(str(exc))
                over = False
        for s in self.slots:
            s.pages.setVisible(not over)
        self.slot_split.setMaximumHeight(                 # sovrapposti: restano solo nomi e rep
            max(s.minimumSizeHint().height() for s in self.slots) if over else 16777215)
        self._layout.setStretchFactor(self.slot_split, 0 if over else 3)
        self.canvas.setVisible(over)
        self.size.setVisible(over)
        self.video_chip.setVisible(not over)
        self.gonio_chip.setVisible(not over)
        self.skeleton_btn.setEnabled(a is not None or b is not None)
        first = a or b
        if first is None:
            self.clock.setup(0, 0)
        else:
            x, y = self._timing or (a or first, b or first)
            duration = (max(x.duration, y.duration) if self.mode == "real" else (x.duration + y.duration) / 2)
            self.clock.setup(n_steps(x, y, self.mode), duration)
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, self.clock.n - 1))
        self.slider.setValue(self.clock.step)
        self.slider.blockSignals(False)
        mark_keys(self.slider, self._pair and (self._timing, self._pair), [c.color for c in self.slots], self.mode,
                  self.clock.n)
        self._plot()
        self._redraw()

    def _refresh_series(self) -> None:
        self.clock.pause()
        a = self.slots[0]
        if a.full is None:
            return
        try:
            self.series.set_data(rep_lifts(a.full, a.reps), self.graphs._chosen)
            self.say("")
        except ValueError as exc:
            self.say(str(exc))

    def _series_angle(self, key: str, on: bool) -> None:
        self.graphs._toggle(key, on)                     # stessa scelta nelle altre viste
        self.graphs.chips.set_curves(self.graphs.colors, self.graphs._chosen & set(self.graphs.colors))
        self._refresh_series()

    def _plot(self) -> None:
        self._aligned = None
        if self._pair is not None:
            a, b = self._timing
            try:
                self._aligned = align(a, b, self.mode)
            except ValueError as exc:                    # es. nessun angolo in comune
                self.say(str(exc))
        if self._aligned is None:
            self.graphs.set_data(None)
        else:
            self.graphs.set_data(self._aligned, a.label, b.label, self._pair)
            self.graphs.set_position(self.clock.pos)
        appeared = self.graphs.isHidden() and self._aligned is not None
        self.graphs.setVisible(self._aligned is not None)
        if appeared:
            QTimer.singleShot(0, self._balance)

    def export_csv(self) -> None:
        if self._aligned is None:
            return
        a, b = self.slots
        try:
            self.say(f"CSV salvato: {export_comparison(self._aligned, (a.path, a.rep), (b.path, b.rep))}")
        except OSError as exc:
            self.say(f"CSV non salvato: {exc}")

    def _option(self, name: str, on: bool) -> None:
        QSettings("Kinemetra", "Kinemetra").setValue(f"duel/{name}", on)
        self._redraw()

    def _slid(self, value: int) -> None:
        self.clock.jump(value)

    def _rebalance(self) -> None:
        """Sono cambiate le cose da mostrare sotto: si ricalcola, anche dopo un bordo spostato."""
        self._dragged = False
        QTimer.singleShot(0, self._balance)

    def _balance(self) -> None:
        """Sotto solo quanto serve a grafici e metriche, tutto il resto ai video."""
        total = sum(self._split.sizes())
        if total > 0 and not self.graphs.isHidden() and not self._dragged:
            low = min(self.graphs.wanted_height(), total // 2)      # con tanti angoli la tabella scorre
            self._split.setSizes([total - low, low])

    def showEvent(self, e) -> None:
        super().showEvent(e)
        QTimer.singleShot(0, self._balance)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        QTimer.singleShot(0, self._balance)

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
        lifts = [s.lift() for s in self.slots]
        if not any(lifts) or self.clock.n < 1:
            return [None, None]
        a, b = self._timing or (lift or next(x for x in lifts if x) for lift in lifts)
        return [f if lift else None for f, lift in zip(frames_at(a, b, self.clock.pos, self.mode), lifts)]

    def _redraw(self) -> None:
        frames = self.current_frames()
        lifts = [s.lift() for s in self.slots]
        if self.series_chip.isChecked():
            return
        if frames == [None, None]:
            self.time.setText("—")
            return
        parts = [f"{s.tag} {(f - lift.start) / lift.fps:.2f} s" for s, lift, f in zip(self.slots, lifts, frames)
                 if lift is not None]
        pct = f"{self.clock.pos * 100:.0f} %  ·  " if self.mode != "real" else ""
        self.time.setText(pct + "  ".join(parts))
        if self.overlaid and self._pair is not None:
            draw_overlay(self, frames)
        else:
            draw_views(self, lifts, frames)

    def close_videos(self) -> None:
        self.clock.pause()
        self.loader.close()
