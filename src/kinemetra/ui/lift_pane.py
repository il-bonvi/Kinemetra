"""Pannello di una alzata nel confronto: video, intervallo e punti chiave."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                               QWidget)

from kinemetra.compare import Lift
from kinemetra.ui.player import PlayerController
from kinemetra.ui.timecode import format_time
from kinemetra.ui.timeline import Timeline
from kinemetra.ui.transport import TransportBar
from kinemetra.ui.video_view import VideoView


class LiftPane(QFrame):
    activated = Signal(object)   # clic dentro il pannello: diventa quello attivo (scorciatoie)
    changed = Signal()           # intervallo, punti chiave o nome cambiati
    open_requested = Signal(object)
    message = Signal(str)

    def __init__(self, tag: str, color: str, parent=None) -> None:
        super().__init__(parent)
        self.tag, self.color = tag, color
        self.lift: Lift | None = None
        self.path: Path | None = None
        self.player = PlayerController(self)
        self.setFrameShape(QFrame.Shape.Box)
        self.setLineWidth(2)
        head = QHBoxLayout()
        title = QLabel(f"<b style='color:{color}; font-size:16px'>{tag}</b>")
        self.name = QLineEdit()
        self.name.setPlaceholderText("Nome (es. Marco, dicembre)")
        self.name.editingFinished.connect(self._renamed)
        open_btn = QPushButton("Apri video…")
        open_btn.clicked.connect(lambda: self.open_requested.emit(self))
        for w in (title, self.name, open_btn):
            head.addWidget(w, 1 if w is self.name else 0)
        self.view, self.timeline, self.transport = VideoView(), Timeline(), TransportBar()
        self.view.setMinimumSize(300, 200)
        self.info = QLabel("Nessun video.")
        marks = QHBoxLayout()
        for text, tip, fn in [("Inizio [I]", "Inizio dell'alzata", self.set_in),
                              ("Fine [O]", "Fine dell'alzata", self.set_out),
                              ("Punto chiave [K]", "Aggiunge un punto chiave (frame omologo nelle due alzate)", self.add_key),
                              ("Togli [Maiusc+K]", "Toglie il punto chiave piu' vicino", self.remove_key)]:
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _=False, f=fn: f())
            marks.addWidget(b)
        lay = QVBoxLayout(self)
        lay.addLayout(head)
        lay.addWidget(self.view, 1)
        lay.addWidget(self.timeline)
        lay.addWidget(self.transport)
        lay.addLayout(marks)
        lay.addWidget(self.info)
        p, tr = self.player, self.transport
        p.frame_changed.connect(self._on_frame)
        p.playing_changed.connect(tr.set_playing)
        p.playing_changed.connect(self.view.set_fast)
        tr.step.connect(p.step)
        tr.to_start.connect(lambda: (p.pause(), p.seek(0)))
        tr.to_end.connect(lambda: (p.pause(), p.seek(p.n_frames - 1)))
        tr.play_toggled.connect(p.toggle)
        tr.speed_changed.connect(p.set_speed)
        self.timeline.seek_requested.connect(p.jump)
        for w in self.findChildren(QWidget):
            w.installEventFilter(self)
        self.set_active(False)

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress:
            self.activated.emit(self)
        return False

    def set_active(self, on: bool) -> None:
        self.setStyleSheet(f"LiftPane {{ border: 2px solid {self.color if on else 'transparent'}; }}")

    # --- dati --------------------------------------------------------------------------
    def set_lift(self, lift: Lift, working: Path, fps: float, n_frames: int) -> None:
        self.lift, self.path = lift, Path(working)
        self.name.setText(lift.label)
        self.player.load(self.path, fps, n_frames)
        self.timeline.set_length(n_frames)
        self._refresh()
        self.player.seek(lift.start)

    def _renamed(self) -> None:
        if self.lift and self.name.text().strip():
            self.lift.label = self.name.text().strip()
            self.changed.emit()

    def _on_frame(self, i: int, frame) -> None:
        self.view.set_frame(frame)
        self.timeline.set_position(i)
        self.transport.set_time(f"{i + 1}/{self.player.n_frames}  {format_time(i, self.player.fps)}")
        lift = self.lift
        if lift is not None and lift.points is not None and i < len(lift.points):
            self.view.set_skeleton(lift.points[i], lift.bad[i])

    def _refresh(self) -> None:
        lift = self.lift
        if lift is None:
            return
        self.timeline.set_marks(lift.start, lift.end)
        self.timeline.set_keys(lift.keys)
        n = lift.end - lift.start + 1
        self.info.setText(f"Alzata: frame {lift.start}-{lift.end} ({n} fr, {lift.duration:.2f} s) · "
                          f"punti chiave: {len(lift.keys)}")

    # --- intervallo e punti chiave -----------------------------------------------------
    def set_in(self) -> None:
        lift, i = self.lift, self.player.index
        if lift is None:
            return
        if i >= lift.end:
            self.message.emit("L'inizio deve stare prima della fine.")
            return
        lift.start = i
        lift.keys = [k for k in lift.keys if k > i]
        self._changed()

    def set_out(self) -> None:
        lift, i = self.lift, self.player.index
        if lift is None:
            return
        if i <= lift.start:
            self.message.emit("La fine deve stare dopo l'inizio.")
            return
        lift.end = i
        lift.keys = [k for k in lift.keys if k < i]
        self._changed()

    def add_key(self) -> None:
        lift, i = self.lift, self.player.index
        if lift is None:
            return
        if not lift.start < i < lift.end:
            self.message.emit("Il punto chiave deve stare dentro l'alzata, tra inizio e fine.")
            return
        lift.keys = sorted({*lift.keys, i})
        self._changed()

    def remove_key(self) -> None:
        lift, i = self.lift, self.player.index
        if lift is None or not lift.keys:
            return
        lift.keys.remove(min(lift.keys, key=lambda k: abs(k - i)))
        self._changed()

    def set_keys(self, keys: list[int]) -> None:
        if self.lift is not None:
            self.lift.keys = sorted(keys)
            self._changed()

    def _changed(self) -> None:
        self._refresh()
        self.changed.emit()

    def close_video(self) -> None:
        self.player.close()
