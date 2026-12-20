"""Barra sottile in alto nell'editor: a chi appartiene il video e l'azione di esportazione."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel

from kinemetra.ui.kit import Button


class TopBar(QFrame):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.context = QLabel("")
        self.context.setObjectName("Muted")
        self.export_btn = Button("Esporta video…", "secondary", tip="Esporta il video annotato (Ctrl+Maiusc+V)")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 4, 12, 4)
        lay.addWidget(self.context, 1)
        lay.addWidget(self.export_btn)

    def set_context(self, text: str) -> None:
        self.context.setText(text)
