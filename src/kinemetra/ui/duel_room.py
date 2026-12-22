"""Stanza Confronto: due alzate (o due rep) affiancate o sovrapposte, con un solo comando di riproduzione."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QHBoxLayout, QLabel, QSlider, QSplitter,
                               QVBoxLayout, QWidget)

from kinemetra.compare import align
from kinemetra.superpose import anchor, frames_at, n_steps, pose_at, superpose
from kinemetra.ui.compare_plot import COLOR_A, COLOR_B, ComparePlot
from kinemetra.ui.duel_canvas import Pose, SkeletonCanvas
from kinemetra.ui.duel_clock import Clock
from kinemetra.ui.duel_loader import DuelLoader
from kinemetra.ui.duel_slot import Choice, DuelSlot
from kinemetra.ui.kit import Button, Chip
from kinemetra.ui.overlay_style import CUSTOM, OverlayStyle
from kinemetra.ui.speed_combo import SpeedCombo


def _button(text: str, tip: str, fn: Callable[[], None], variant: str = "secondary") -> Button:
    b = Button(text, variant, tip=tip)
    b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    b.clicked.connect(lambda _c=False: fn())
    return b


def _chip(text: str, tip: str = "", checked: bool = False) -> Chip:
    c = Chip(text, checked=checked)
    c.setToolTip(tip)
    c.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return c


class DuelRoom(QWidget):
    def __init__(self, params: Callable[[], dict], say: Callable[[str], None], parent=None) -> None:
        super().__init__(parent)
        self.params, self.say = params, say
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

        self.side_chip = _chip("Affiancati", checked=True)
        self.over_chip = _chip("Sovrapposti", "Solo scheletro, caviglie allineate")
        self.pct_chip = _chip("Tempo 0–100 %", "Inizio e fine coincidono, qualunque sia la durata", True)
        self.real_chip = _chip("Tempo reale", "Partono insieme e ognuna dura quanto dura")
        for pair in ((self.side_chip, self.over_chip), (self.pct_chip, self.real_chip)):
            group = QButtonGroup(self)
            for c in pair:
                group.addButton(c)
        self.video_chip = _chip("Video", "Mostra il video sotto lo scheletro (solo affiancati)", True)
        self.far_chip = _chip("Due lati", "Disegna anche il lato lontano dalla camera")
        head = QHBoxLayout()
        head.addWidget(QLabel("<span style='font-size:20px; font-weight:600'>Confronto</span>"))
        head.addSpacing(16)
        for w in (self.side_chip, self.over_chip):
            head.addWidget(w)
        head.addSpacing(16)
        for w in (self.pct_chip, self.real_chip):
            head.addWidget(w)
        head.addStretch(1)
        head.addWidget(self.video_chip)
        head.addWidget(self.far_chip)

        self.slot_split = QSplitter(Qt.Orientation.Horizontal)
        for s in self.slots:
            self.slot_split.addWidget(s)
        self.canvas = SkeletonCanvas()

        self.play_btn = _button("▶  Riproduci", "Spazio", self.clock.toggle, "primary")
        self.play_btn.setMinimumWidth(120)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.valueChanged.connect(self._slid)
        self.time = QLabel("—")
        self.time.setMinimumWidth(170)
        self.speed = SpeedCombo(1.0)
        self.speed.value_changed.connect(self.clock.set_speed)
        self.loop_chip = _chip("Ripeti", checked=True)
        self.loop_chip.toggled.connect(lambda on: setattr(self.clock, "loop", on))
        bar = QHBoxLayout()
        bar.addWidget(_button("‹", "Un passo indietro (←)", lambda: self.clock.move(-1)))
        bar.addWidget(self.play_btn)
        bar.addWidget(_button("›", "Un passo avanti (→)", lambda: self.clock.move(1)))
        bar.addWidget(self.slider, 1)
        bar.addWidget(self.time)
        bar.addWidget(self.speed)
        bar.addWidget(self.loop_chip)

        self.angle = QComboBox()
        self.angle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.angle.currentIndexChanged.connect(lambda _i: self._plot())
        self.plot = ComparePlot()
        self.plot.setMinimumHeight(140)
        self.plot._legend.hide()                  # A e B hanno gli stessi colori delle intestazioni
        self.cursor_line = pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1.5))
        self.plot.addItem(self.cursor_line, ignoreBounds=True)
        self.graph_box = QWidget()
        gl = QVBoxLayout(self.graph_box)
        gl.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel("Angolo"))
        row.addWidget(self.angle)
        row.addStretch(1)
        gl.addLayout(row)
        gl.addWidget(self.plot)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.addLayout(head)
        self._layout = lay
        lay.addWidget(self.slot_split, 3)
        lay.addWidget(self.canvas, 4)
        lay.addLayout(bar)
        lay.addWidget(self.graph_box, 2)

        self.clock.moved.connect(self._on_step)
        self.clock.playing_changed.connect(lambda on: self.play_btn.setText("⏸  Pausa" if on else "▶  Riproduci"))
        for s in self.slots:
            s.chosen.connect(lambda path, slot=s: self.load(slot, path))
            s.changed.connect(self.refresh)
        self.side_chip.toggled.connect(lambda _on: self.refresh())
        self.pct_chip.toggled.connect(lambda _on: self.refresh())
        self.video_chip.toggled.connect(lambda _on: self._redraw())
        self.far_chip.toggled.connect(lambda _on: self._redraw())
        for keys, fn in (("Space", self.clock.toggle), ("Left", lambda: self.clock.move(-1)),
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

    def _failed(self, slot: DuelSlot, message: str) -> None:
        slot.show_picker()
        self.say(message)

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
        self._fill_angles()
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

    def _fill_angles(self) -> None:
        keys = [] if self._pair is None else [k for k in self._pair[0].values if k in self._pair[1].values]
        if [self.angle.itemText(i) for i in range(self.angle.count())] == keys:
            return
        current = self.angle.currentText()
        self.angle.blockSignals(True)
        self.angle.clear()
        self.angle.addItems(keys)
        if current in keys or "knee" in keys:
            self.angle.setCurrentText(current if current in keys else "knee")
        self.angle.blockSignals(False)

    def _plot(self) -> None:
        k = self.angle.currentText()
        self.graph_box.setVisible(self._pair is not None and bool(k))
        if self._pair is None or not k:
            self._aligned = None
            return
        a, b = self._pair
        al = self._aligned = align(a, b, self.mode)
        self.plot.set_curves(al.x, al.a[k], al.b[k], al.unreliable_a[k], al.unreliable_b[k], a.label, b.label,
                             al.xlabel, f"{k} (°)", al.bounds, False)
        self.cursor_line.setValue(self.clock.pos * al.x[-1])

    def _slid(self, value: int) -> None:
        self.clock.pause()
        self.clock.seek(value)

    def _on_step(self, step: int) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(step)
        self.slider.blockSignals(False)
        if self._aligned is not None:
            self.cursor_line.setValue(self.clock.pos * self._aligned.x[-1])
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
        for lift, f, origin, color, flip in zip((a, b), frames, self._origins, (COLOR_A, COLOR_B), (False, mirror)):
            xy, bad = pose_at(lift, f, origin, flip)
            poses.append(Pose(xy, bad, color, lift.side))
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
            color = slot.color                               # scheletro nel colore del lato (A o B)
            style = OverlayStyle(palette=CUSTOM, custom=(color, color, color), side=None if both else lift.side)
            if slot.view.style != style:
                slot.view.set_style(style)
            if slot.view.view_mode != mode:
                slot.view.set_view_mode(mode)

    def close_videos(self) -> None:
        self.clock.pause()
        self.loader.close()
