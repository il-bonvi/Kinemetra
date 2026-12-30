"""Pannello dei tagli: elenco, nuovo taglio, salvataggio."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from kinemetra.ui.kit import Button, HintList
from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time


class SegmentPanel(QWidget):
    new_requested = Signal()
    play_requested = Signal()
    remove_requested = Signal(int)
    export_requested = Signal()
    keep_requested = Signal()
    selected_changed = Signal(int)
    goto_requested = Signal(int)  # doppio clic: porta il player sull'inizio del taglio

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(270)
        self._on = False
        self._count = self._pending = 0
        lay = QVBoxLayout(self)
        how = QLabel("Mouse: clic e trascinamento scorrono il video. Le maniglie gialle cambiano inizio e fine. "
                     "Maiusc+trascina crea un taglio (o sposta quello sotto).\n\n"
                     "X  nuovo taglio qui\n"
                     "I / O  inizio / fine\n"
                     "↑ / ↓  taglio precedente / successivo\n"
                     "Maiusc+I / Maiusc+O  vai a inizio / fine\n"
                     "L  ripeti il taglio\n"
                     "Canc  elimina\n"
                     "Ctrl+E  salva")
        how.setWordWrap(True)
        how.setObjectName("Muted")
        lay.addWidget(how)
        self._new = self._button("Nuovo taglio qui  [X]", "Un taglio di 3 secondi dal frame mostrato (X o Invio)",
                                 self.new_requested.emit)
        lay.addWidget(self._new)
        self._list = HintList("Nessun taglio.")
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.currentRowChanged.connect(self.selected_changed)
        self._list.itemClicked.connect(lambda _: self.goto_requested.emit(self._list.currentRow()))
        lay.addWidget(self._list, 1)
        self._play = self._button("Riproduci il taglio", "Ripete il taglio scelto", self.play_requested.emit)
        self._remove = self._button("Elimina il taglio  [Canc]", "Toglie il taglio scelto dall'elenco",
                                    lambda: self.remove_requested.emit(self._list.currentRow()))
        self._export = self._button("Salva i tagli  [Ctrl+E]", "Un video per ogni taglio; l'originale resta",
                                    self.export_requested.emit, "primary")
        self._keep = self._button("Tieni solo i tagli…", "Salva i tagli ed elimina il video originale "
                                  "(chiede conferma)", self.keep_requested.emit)
        for b in (self._play, self._remove, self._export, self._keep):
            lay.addWidget(b)
        self.set_enabled(False)

    def minimumSizeHint(self) -> QSize:
        """Altezza alla larghezza vera: Qt la calcola con il testo a capo strettissimo, e il pannello
        diventa altissimo, coi pulsanti fuori vista."""
        width = max(self.width(), self.minimumWidth())
        return QSize(super().minimumSizeHint().width(), self.layout().totalHeightForWidth(width))

    @staticmethod
    def _button(text: str, tip: str, fn, variant: str = "secondary") -> Button:
        b = Button(text, variant, tip=tip)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda _=False: fn())
        return b

    def set_segments(self, segments: SegmentList, fps: float, current: int = -1) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        for i, s in enumerate(segments, 1):
            text = (f"{i}. {format_time(s.start, fps)} → {format_time(s.end + 1, fps)}"
                    f"  ({s.n_frames / fps:.2f} s)")
            if s.output:
                text += f"\n    ✓ {s.output.name}"
            self._list.addItem(text)
        self._list.setCurrentRow(current if 0 <= current < self._list.count() else -1)
        self._list.blockSignals(False)
        self._count, self._pending = len(segments), len(segments.pending())
        self._update()

    def select(self, i: int) -> None:
        self._list.blockSignals(True)
        self._list.setCurrentRow(i)
        self._list.blockSignals(False)
        self._update()

    def selected(self) -> int:
        return self._list.currentRow()

    def set_enabled(self, on: bool) -> None:
        self._on = on
        self._update()

    def _update(self) -> None:
        chosen = self._on and self._list.currentRow() >= 0
        self._new.setEnabled(self._on)
        self._list.setEnabled(self._on)
        self._play.setEnabled(chosen)
        self._remove.setEnabled(chosen)
        self._export.setEnabled(self._on and self._pending > 0)
        self._keep.setEnabled(self._on and self._count > 0)
