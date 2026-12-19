"""Barra dei comandi di riproduzione: passi, play, velocita', tempo."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

from kinemetra.ui import theme
from kinemetra.ui.speed_combo import SpeedCombo
from kinemetra.ui.speeds import DEFAULT as SPEEDS  # noqa: F401  (le velocita' predefinite)

VIEWS = [("Video", "video"), ("Solo scheletro", "black"), ("Affiancati", "side")]
REPEAT_DELAY_MS = 350      # pausa prima che il pulsante tenuto premuto cominci a ripetere
REPEAT_EVERY_MS = 40       # poi un passo ogni 40 ms (circa 25 al secondo)


class TransportBar(QWidget):
    step = Signal(int)
    to_start = Signal()
    to_end = Signal()
    play_toggled = Signal()
    speed_changed = Signal(float)
    view_changed = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self._play = self._button(None, "▶", "Riproduci / pausa (Spazio)", self.play_toggled.emit, 52)
        buttons = [
            self._button(None, "⏮", "Primo frame (Home)", self.to_start.emit),
            self._button(None, "−10", "10 frame indietro (Maiusc+←) · tieni premuto per ripetere",
                         lambda: self.step.emit(-10), repeat=True),
            self._button(None, "−1", "Un frame indietro (←) · tieni premuto per ripetere",
                         lambda: self.step.emit(-1), repeat=True),
            self._play,
            self._button(None, "+1", "Un frame avanti (→) · tieni premuto per ripetere",
                         lambda: self.step.emit(1), repeat=True),
            self._button(None, "+10", "10 frame avanti (Maiusc+→) · tieni premuto per ripetere",
                         lambda: self.step.emit(10), repeat=True),
            self._button(None, "⏭", "Ultimo frame (Fine)", self.to_end.emit),
        ]
        for b in buttons:
            lay.addWidget(b)
        self._speed = SpeedCombo(1.0)
        self._speed.value_changed.connect(self.speed_changed.emit)
        lay.addWidget(self._speed)
        self._view = QComboBox()
        for name, _ in VIEWS:
            self._view.addItem(name)
        self._view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._view.setToolTip("Vista: video, solo scheletro su nero, oppure affiancati (V)")
        self._view.currentIndexChanged.connect(lambda i: self.view_changed.emit(VIEWS[i][1]))
        lay.addWidget(self._view)
        lay.addStretch(1)
        self._time = QLabel("—")
        theme.tabular(self._time)
        lay.addWidget(self._time)

    @staticmethod
    def _button(lay, text, tip, fn, width=44, repeat=False) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFixedWidth(width)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if repeat:                                   # tenuto premuto, ripete il passo
            b.setAutoRepeat(True)
            b.setAutoRepeatDelay(REPEAT_DELAY_MS)
            b.setAutoRepeatInterval(REPEAT_EVERY_MS)
        b.clicked.connect(lambda _=False: fn())
        if lay is not None:
            lay.addWidget(b)
        return b

    def set_playing(self, playing: bool) -> None:
        self._play.setText("⏸" if playing else "▶")

    def set_time(self, text: str) -> None:
        self._time.setText(text)

    def set_speed_index(self, delta: int) -> None:
        self._speed.step(delta)

    def set_view(self, mode: str) -> None:
        """Imposta la vista (video | black | side) come se la scegliessi qui."""
        self._view.setCurrentIndex(max(0, [m for _, m in VIEWS].index(mode)))

    def view(self) -> str:
        return VIEWS[self._view.currentIndex()][1]

    def cycle_view(self) -> None:
        self._view.setCurrentIndex((self._view.currentIndex() + 1) % len(VIEWS))
