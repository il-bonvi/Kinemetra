"""Barra dei comandi di riproduzione: passi, play, velocita', tempo."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from kinemetra.ui import icons, theme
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
    lock_toggled = Signal(bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.lock = self._button("unlock", "", lambda: None)
        self.lock.setCheckable(True)
        self.lock.toggled.connect(self._show_lock_state)
        self.lock.toggled.connect(self.lock_toggled)
        self.lock.hide()                        # lo mostra solo chi ha qualcosa da bloccare
        self._show_lock_state(False)
        lay.addWidget(self.lock)
        self._play = self._button("play", "Riproduci / pausa (Spazio)", self.play_toggled.emit, 52)
        buttons = [
            self._button("first", "Primo frame (Home)", self.to_start.emit),
            self._button("prev10", "10 frame indietro (Maiusc+←) · tieni premuto per ripetere",
                         lambda: self.step.emit(-10), repeat=True),
            self._button("prev", "Un frame indietro (←) · tieni premuto per ripetere",
                         lambda: self.step.emit(-1), repeat=True),
            self._play,
            self._button("next", "Un frame avanti (→) · tieni premuto per ripetere",
                         lambda: self.step.emit(1), repeat=True),
            self._button("next10", "10 frame avanti (Maiusc+→) · tieni premuto per ripetere",
                         lambda: self.step.emit(10), repeat=True),
            self._button("last", "Ultimo frame (Fine)", self.to_end.emit),
        ]
        for b in buttons:
            lay.addWidget(b)
        lay.addSpacing(10)
        self._speed = SpeedCombo(1.0)
        self._speed.value_changed.connect(self.speed_changed.emit)
        lay.addWidget(self._button("minus", "Più lento (la velocità scende di un gradino)",
                                   lambda: self._speed.step(-1), 34))
        lay.addWidget(self._speed)
        lay.addWidget(self._button("plus", "Più veloce (la velocità sale di un gradino)",
                                   lambda: self._speed.step(1), 34))
        self._view = QComboBox()
        for name, _ in VIEWS:
            self._view.addItem(name)
        self._view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._view.setToolTip("Vista: video, solo scheletro su nero, oppure affiancati (V)")
        self._view.currentIndexChanged.connect(lambda i: self.view_changed.emit(VIEWS[i][1]))
        self._view.setMinimumWidth(96)
        lay.addWidget(self._view)
        lay.addStretch(1)
        self._time = QLabel("—")
        theme.tabular(self._time)
        self._time.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)   # cede spazio ai comandi
        self._time.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lay.addWidget(self._time)

    @staticmethod
    def _button(name, tip, fn, width=38, repeat=False) -> QPushButton:
        """Pulsante con icona (`name` è anche il suo nome accessibile)."""
        b = QPushButton()
        b.setIcon(icons.icon(name, 20))
        b.setIconSize(QSize(20, 20))
        b.setAccessibleName(name)
        b.setToolTip(tip)
        b.setFixedSize(width, 32)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if repeat:                                   # tenuto premuto, ripete il passo
            b.setAutoRepeat(True)
            b.setAutoRepeatDelay(REPEAT_DELAY_MS)
            b.setAutoRepeatInterval(REPEAT_EVERY_MS)
        b.clicked.connect(lambda _=False: fn())
        return b

    def _show_lock_state(self, locked: bool) -> None:
        self.lock.setIcon(icons.icon("lock" if locked else "unlock", 20))
        self.lock.setToolTip("Barra bloccata: rep, punti chiave, inizio e fine non si toccano. Premi per sbloccare."
                             if locked else "Blocca la barra: rep, punti chiave, inizio e fine")

    def hide_view(self) -> None:
        """Per chi ha la sua scelta di vista (il Confronto)."""
        self._view.hide()

    def set_playing(self, playing: bool) -> None:
        self._play.setIcon(icons.icon("pause" if playing else "play", 20))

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
