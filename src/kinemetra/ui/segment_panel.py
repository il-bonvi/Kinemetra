"""Pannello dei tagli: marcatori, elenco, esportazione."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from kinemetra.ui.kit import FlowLayout, HintList
from kinemetra.ui.segments import SegmentList
from kinemetra.ui.timecode import format_time


class SegmentPanel(QWidget):
    set_in = Signal()
    set_out = Signal()
    add_requested = Signal()
    remove_requested = Signal(int)
    export_requested = Signal()
    goto_requested = Signal(int)  # doppio clic: porta il player e i marcatori sul taglio

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumWidth(270)
        lay = QVBoxLayout(self)
        self._in = QLabel()
        self._out = QLabel()
        for label, text, tip, sig in [(self._in, "Inizio [I]", "Segna l'inizio (I)", self.set_in),
                                      (self._out, "Fine [O]", "Segna la fine (O)", self.set_out)]:
            row = QHBoxLayout()
            b = self._button(text, tip, sig.emit)
            row.addWidget(b)
            row.addWidget(label, 1)
            lay.addLayout(row)
        self._add = self._button("Aggiungi taglio  [Invio]",
                                 "Aggiunge l'intervallo marcato (senza marcatori: tutto il video)",
                                 self.add_requested.emit)
        lay.addWidget(self._add)
        lay.addWidget(QLabel("Tagli (doppio clic per rivederli):"))
        self._list = HintList("Nessun taglio.\nSegna inizio (I) e fine (O), poi «Aggiungi».")
        self._list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._list.itemDoubleClicked.connect(lambda _: self.goto_requested.emit(self._list.currentRow()))
        lay.addWidget(self._list, 1)
        row = FlowLayout(gap=6, equal=True)
        self._remove = self._button("Elimina  [Canc]", "Elimina il taglio selezionato",
                                    lambda: self.remove_requested.emit(self._list.currentRow()))
        self._export = self._button("Esporta  [Ctrl+E]", "Salva un clip per ogni taglio non esportato",
                                    self.export_requested.emit)
        row.addWidget(self._remove)
        row.addWidget(self._export)
        lay.addLayout(row)
        self.set_marks(None, None, 25.0)
        self.set_enabled(False)

    @staticmethod
    def _button(text: str, tip: str, fn) -> QPushButton:
        b = QPushButton(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.clicked.connect(lambda _=False: fn())
        return b

    @staticmethod
    def _mark_text(frame: int | None, fps: float) -> str:
        return "—" if frame is None else f"{frame} · {format_time(frame, fps)}"

    def set_marks(self, start: int | None, end: int | None, fps: float) -> None:
        self._in.setText(self._mark_text(start, fps))
        self._out.setText(self._mark_text(end, fps))

    def set_segments(self, segments: SegmentList, fps: float) -> None:
        row = self._list.currentRow()
        self._list.clear()
        for i, s in enumerate(segments, 1):
            text = (f"{i}. {format_time(s.start, fps)} → {format_time(s.end + 1, fps)}"
                    f"  ({s.n_frames} fr, {s.n_frames / fps:.2f} s)")
            if s.output:
                text += f"\n    ✓ {s.output.name}"
            self._list.addItem(text)
        if self._list.count():
            self._list.setCurrentRow(min(max(row, 0), self._list.count() - 1))
        self._export.setEnabled(bool(segments.pending()))

    def selected(self) -> int:
        return self._list.currentRow()

    def set_enabled(self, on: bool) -> None:
        for w in (self._add, self._remove, self._export, self._list):
            w.setEnabled(on)
