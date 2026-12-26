"""Barra sottile in alto nell'editor: contesto, avanzamento, palette e azione consigliata."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from kinemetra.ui import progress_strip as ps
from kinemetra.ui.kit import Button


class TopBar(QFrame):
    primary_clicked = Signal(str)         # "analyze" | "confirm" | "export"
    palette_clicked = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.context = QLabel("")
        self.context.setObjectName("Muted")
        self.strip = ps.ProgressStrip()
        self.palette_btn = Button("Comandi\n[Ctrl+P]", "ghost", tip="Cerca un comando (Ctrl+P)")
        self.export_btn = Button("Esporta video…\n[Ctrl+Maiusc+V]", "secondary", tip="Esporta il video annotato (Ctrl+Maiusc+V)")
        self.primary = Button("Analizza", "primary")
        self.primary.hide()
        self._key = ""
        self.palette_btn.clicked.connect(lambda _c=False: self.palette_clicked.emit())
        self.primary.clicked.connect(lambda _c=False: self.primary_clicked.emit(self._key))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 4, 12, 4)
        lay.setSpacing(12)
        lay.addWidget(self.context, 1)
        lay.addWidget(self.strip)
        lay.addWidget(self.palette_btn)
        lay.addWidget(self.export_btn)
        lay.addWidget(self.primary)

    def set_context(self, text: str) -> None:
        self.context.setText(text)

    def set_progress(self, has_video: bool, analysed: bool, confirmed: int, pending: int) -> None:
        self.strip.set_states(ps.states(has_video, analysed, confirmed, pending))
        sug = ps.suggestion(has_video, analysed, pending)
        self.primary.setVisible(sug is not None)
        self.export_btn.setVisible(sug is None or sug[1] != "export")
        if sug:
            self.primary.setText(sug[0].replace("  [", "\n["))       # scorciatoia a capo: resta stretto
            self._key = sug[1]
