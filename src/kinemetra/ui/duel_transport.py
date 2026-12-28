"""Comandi di riproduzione del Confronto: barra, pulsanti, «Ripeti» e tasti (`room`: DuelRoom)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout

from kinemetra.ui.duel_header import chip
from kinemetra.ui.duel_slider import KeySlider
from kinemetra.ui.transport import TransportBar


def add_transport(room, layout: QVBoxLayout) -> None:
    """Crea `room.slider`, `room.transport`, `room.loop_chip`, `room.time` e li mette in `layout`."""
    clock = room.clock
    room.slider = KeySlider()
    room.slider.valueChanged.connect(lambda value: clock.jump(value))
    room.transport = TransportBar()                  # gli stessi comandi del video normale
    room.transport.hide_view()
    room.transport.step.connect(clock.move)
    room.transport.to_start.connect(lambda: clock.move(-clock.n))
    room.transport.to_end.connect(lambda: clock.move(clock.n))
    room.transport.play_toggled.connect(clock.toggle)
    room.transport.speed_changed.connect(clock.set_speed)
    room.loop_chip = chip("Ripeti", "L", True)
    room.loop_chip.toggled.connect(lambda on: setattr(clock, "loop", on))
    room.time = QLabel("—")
    layout.addWidget(room.slider)
    bar = QHBoxLayout()
    bar.addWidget(room.transport)
    bar.addWidget(room.note, 1)
    bar.addWidget(room.time)
    bar.addWidget(room.loop_chip)
    layout.addLayout(bar)
    for keys, fn in (("J", lambda: clock.move(-1)),
                     ("[", lambda: room.transport.set_speed_index(-1)),
                     ("]", lambda: room.transport.set_speed_index(1)), ("L", room.loop_chip.toggle),
                     ("Space", clock.toggle), ("Left", lambda: clock.move(-1)),
                     ("Right", lambda: clock.move(1)), ("Shift+Left", lambda: clock.move(-10)),
                     ("Shift+Right", lambda: clock.move(10)), ("Home", lambda: clock.move(-clock.n)),
                     ("End", lambda: clock.move(clock.n))):
        QShortcut(QKeySequence(keys), room, activated=fn, context=Qt.ShortcutContext.WidgetWithChildrenShortcut)
