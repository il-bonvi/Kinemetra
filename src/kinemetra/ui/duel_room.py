"""Stanza Confronto: due alzate (o due rep) affiancate o sovrapposte, con un solo comando di riproduzione."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QSplitter, QVBoxLayout, QWidget

from kinemetra.compare import align
from kinemetra.superpose import anchor, frames_at, n_steps, pose_at, superpose
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B
from kinemetra.ui.duel_canvas import Pose, SkeletonCanvas
from kinemetra.ui.duel_clock import Clock
from kinemetra.ui.duel_graphs import DuelGraphs, angle_labels
from kinemetra.ui.duel_header import DuelHeader, chip
from kinemetra.ui.duel_loader import DuelLoader
from kinemetra.ui.duel_picker import Choice
from kinemetra.ui.duel_skeleton import DuelSkeleton, angle_shown
from kinemetra.ui.duel_slot import DuelSlot
from kinemetra.ui.overlay_style import OverlayStyle
from kinemetra.ui.transport import TransportBar


class DuelRoom(QWidget):
    look_changed = Signal(object)        # video di lavoro di cui sono cambiati i segmenti mostrati

    def __init__(self, params: Callable[[], dict], say: Callable[[str], None],
                 look: Callable[[], OverlayStyle] = OverlayStyle, parent=None) -> None:
        super().__init__(parent)
        self.params, self.say = params, say
        self.skeleton = DuelSkeleton(look, say, self)
        self.skeleton.changed.connect(self._skeleton_changed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.clock = Clock(self)
        self.loader = DuelLoader(params, self)
        self.loader.loaded.connect(self._loaded)
        self.loader.failed.connect(self._failed)
        self.slots = (DuelSlot("A", COLOR_A), DuelSlot("B", COLOR_B))
        self._shown: dict[DuelSlot, int] = {}            # frame mostrato per lato
        self._origins: list = [None, None]
        self._pair = None                                # (alzata A, alzata B) confrontabili
        self._aligned = None

        head = DuelHeader()
        self.side_chip, self.over_chip, self.pct_chip, self.real_chip = (
            head.side_chip, head.over_chip, head.pct_chip, head.real_chip)
        self.video_chip, self.far_chip, self.gonio_chip = head.video_chip, head.far_chip, head.gonio_chip
        self.skeleton_btn = head.skeleton_btn
        self.skeleton_btn.clicked.connect(lambda _c=False: self._skeleton_menu())

        self.slot_split = QSplitter(Qt.Orientation.Horizontal)
        for s in self.slots:
            self.slot_split.addWidget(s)
        self.canvas = SkeletonCanvas()
        self.canvas.clicked.connect(self._canvas_clicked)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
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

        media = QWidget()
        ml = QVBoxLayout(media)
        ml.setContentsMargins(0, 0, 0, 0)
        ml.addWidget(self.slot_split, 3)
        ml.addWidget(self.canvas, 4)
        ml.addWidget(self.slider)
        bar = QHBoxLayout()
        self.time = QLabel("—")
        bar.addWidget(self.transport, 1)
        bar.addWidget(self.time)
        bar.addWidget(self.loop_chip)
        ml.addLayout(bar)
        self._layout = ml
        split = QSplitter(Qt.Orientation.Vertical)       # il bordo si trascina: piu' video o piu' grafici
        split.addWidget(media)
        split.addWidget(self.graphs)
        split.setChildrenCollapsible(False)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.addLayout(head)
        lay.addWidget(split, 1)

        self.clock.moved.connect(self._on_step)
        self.clock.playing_changed.connect(self.transport.set_playing)
        for s in self.slots:
            s.chosen.connect(lambda path, slot=s: self.load(slot, path))
            s.changed.connect(self.refresh)
            s.view.element_clicked.connect(
                lambda kind, key, pos, slot=s: self.skeleton.show_hits([(slot.tag, slot.path, kind, key)], pos))
        self.side_chip.toggled.connect(lambda _on: self.refresh())
        self.pct_chip.toggled.connect(lambda _on: self.refresh())
        self.video_chip.toggled.connect(lambda on: self._option("video", on))
        self.gonio_chip.toggled.connect(lambda on: self._option("gonio", on))
        self.far_chip.toggled.connect(lambda _on: self._redraw())
        for keys, fn in (("K", self.clock.toggle), ("J", lambda: self.clock.move(-1)),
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

    def _skeleton_menu(self) -> None:
        videos = [(s.tag, s.path) for s in self.slots if s.path is not None]
        self.skeleton.show_parts(videos, self.skeleton_btn.mapToGlobal(self.skeleton_btn.rect().bottomLeft()))

    def _canvas_clicked(self, found: list, pos) -> None:
        shown = [s for s, lift in zip(self.slots, self._pair or ()) if lift is not None]
        self.skeleton.show_hits([(shown[n].tag, shown[n].path, kind, key) for n, kind, key in found], pos)

    def _skeleton_changed(self, video: Path) -> None:
        self._redraw()
        self.look_changed.emit(video)

    # --- stato -----------------------------------------------------------------------------
    def refresh(self) -> None:
        """Dopo un cambio di video, rep o vista: coppia, inquadratura, orologio, grafico."""
        a, b = (s.lift() for s in self.slots)
        over = self.overlaid and a is not None and b is not None
        self._pair = self._aligned = None
        if a is not None and b is not None:
            try:
                self._origins = [anchor(a), anchor(b)]
                self.canvas.set_box(superpose(a, b, "linear").box())
                self._pair = (a, b)
            except ValueError as exc:
                self.say(str(exc))
                over = False
        for s in self.slots:
            s.pages.setVisible(not over)
        self.slot_split.setMaximumHeight(                 # sovrapposti: restano solo nomi e rep
            max(s.minimumSizeHint().height() for s in self.slots) if over else 16777215)
        self._layout.setStretchFactor(self.slot_split, 0 if over else 3)
        self.canvas.setVisible(over)
        self.video_chip.setVisible(not over)
        self.gonio_chip.setVisible(not over)
        self.skeleton_btn.setEnabled(a is not None or b is not None)
        first = a or b
        if first is None:
            self.clock.setup(0, 0)
        else:
            x, y = a or first, b or first
            duration = (max(x.duration, y.duration) if self.mode == "real" else (x.duration + y.duration) / 2)
            self.clock.setup(n_steps(x, y, self.mode), duration)
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, self.clock.n - 1))
        self.slider.setValue(self.clock.step)
        self.slider.blockSignals(False)
        self._plot()
        self._redraw()

    def _plot(self) -> None:
        self._aligned = None
        if self._pair is not None:
            a, b = self._pair
            try:
                self._aligned = align(a, b, self.mode)
            except ValueError as exc:                    # es. nessun angolo in comune
                self.say(str(exc))
        if self._aligned is None:
            self.graphs.set_data(None)
        else:
            self.graphs.set_data(self._aligned, a.label, b.label)
            self.graphs.set_position(self.clock.pos)
        self.graphs.setVisible(self._aligned is not None)

    def _option(self, name: str, on: bool) -> None:
        QSettings("Kinemetra", "Kinemetra").setValue(f"duel/{name}", on)
        self._redraw()

    def _slid(self, value: int) -> None:
        self.clock.pause()
        self.clock.seek(value)

    def _on_step(self, step: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(step)
        self.slider.blockSignals(False)
        self.graphs.set_position(self.clock.pos)
        self._redraw()

    def current_frames(self) -> list[float | None]:
        lifts = [s.lift() for s in self.slots]
        if not any(lifts) or self.clock.n < 1:
            return [None, None]
        a, b = (lift or next(x for x in lifts if x) for lift in lifts)
        return [f if lift else None for f, lift in zip(frames_at(a, b, self.clock.pos, self.mode), lifts)]

    def _redraw(self) -> None:
        frames = self.current_frames()
        lifts = [s.lift() for s in self.slots]
        if frames == [None, None]:
            self.time.setText("—")
            return
        parts = [f"{s.tag} {(f - lift.start) / lift.fps:.2f} s" for s, lift, f in zip(self.slots, lifts, frames)
                 if lift is not None]
        pct = f"{self.clock.pos * 100:.0f} %  ·  " if self.mode == "linear" else ""
        self.time.setText(pct + "  ".join(parts))
        if self.overlaid and self._pair is not None:
            self._draw_overlay(frames)
        else:
            self._draw_views(lifts, frames)

    def _draw_overlay(self, frames) -> None:
        a, b = self._pair
        mirror = a.facing * b.facing < 0
        poses = []
        for slot, lift, f, origin, flip in zip(self.slots, (a, b), frames, self._origins, (False, mirror)):
            xy, bad = pose_at(lift, f, origin, flip)
            poses.append(Pose(xy, bad, slot.color, lift.side, self._style(slot, lift)))
        self.canvas.both = self.far_chip.isChecked()
        self.canvas.set_poses(poses)

    def _draw_views(self, lifts, frames) -> None:
        mode = "video" if self.video_chip.isChecked() else "black"
        both = self.far_chip.isChecked()
        for slot, lift, f in zip(self.slots, lifts, frames):
            if lift is None:
                continue
            index = int(round(f))
            if self._shown.get(slot) != index:
                image = self.loader.read(slot, index)
                if image is None:
                    continue
                self._shown[slot] = index
                slot.view.set_frame(image)
                slot.view.set_skeleton(lift.points[index], lift.bad[index])
            style = self._style(slot, lift)
            if slot.view.style != style:
                slot.view.set_style(style)
            if slot.view.view_mode != mode:
                slot.view.set_view_mode(mode)
            angles = []
            if self.gonio_chip.isChecked():
                keys = [k for k in self.graphs.visible_keys() if angle_shown(style, lift, k)]
                angles = angle_labels(lift, index, keys, self.graphs.colors)
            slot.view.set_angles(angles)

    def _style(self, slot: DuelSlot, lift) -> OverlayStyle:
        return self.skeleton.style(slot.path, slot.color, None if self.far_chip.isChecked() else lift.side)

    def close_videos(self) -> None:
        self.clock.pause()
        self.loader.close()
