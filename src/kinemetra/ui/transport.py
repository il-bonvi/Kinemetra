"""Barra dei comandi di riproduzione: passi, play, velocita', tempo."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

SPEEDS = [0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0]
VIEWS = [("Video", "video"), ("Solo scheletro", "black"), ("Affiancati", "side")]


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
            self._button(None, "−10", "10 frame indietro (Maiusc+←)", lambda: self.step.emit(-10)),
            self._button(None, "−1", "Un frame indietro (←)", lambda: self.step.emit(-1)),
            self._play,
            self._button(None, "+1", "Un frame avanti (→)", lambda: self.step.emit(1)),
            self._button(None, "+10", "10 frame avanti (Maiusc+→)", lambda: self.step.emit(10)),
            self._button(None, "⏭", "Ultimo frame (Fine)", self.to_end.emit),
        ]
        for b in buttons:
            lay.addWidget(b)
        self._speed = QComboBox()
        self._speed.addItems([f"{s:g}x" for s in SPEEDS])
        self._speed.setCurrentIndex(SPEEDS.index(1.0))
        self._speed.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._speed.setToolTip("Velocita' ([ e ])")
        self._speed.currentIndexChanged.connect(lambda i: self.speed_changed.emit(SPEEDS[i]))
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
        self._time.setStyleSheet("font-family: monospace;")
        lay.addWidget(self._time)

    @staticmethod
    def _button(lay, text, tip, fn, width=44) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFixedWidth(width)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda _=False: fn())
        if lay is not None:
            lay.addWidget(b)
        return b

    def set_playing(self, playing: bool) -> None:
        self._play.setText("⏸" if playing else "▶")

    def set_time(self, text: str) -> None:
        self._time.setText(text)

    def set_speed_index(self, delta: int) -> None:
        self._speed.setCurrentIndex(max(0, min(len(SPEEDS) - 1, self._speed.currentIndex() + delta)))

    def set_view(self, mode: str) -> None:
        """Imposta la vista (video | black | side) come se la scegliessi qui."""
        self._view.setCurrentIndex(max(0, [m for _, m in VIEWS].index(mode)))

    def view(self) -> str:
        return VIEWS[self._view.currentIndex()][1]

    def cycle_view(self) -> None:
        self._view.setCurrentIndex((self._view.currentIndex() + 1) % len(VIEWS))
