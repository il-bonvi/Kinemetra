"""Pannello: superficie con titolo e bordo da 1 px."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class Panel(QFrame):
    def __init__(self, title: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Panel")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(12, 10, 12, 12)
        self._lay.setSpacing(8)
        self.title = QLabel(title)
        self.title.setObjectName("PanelTitle")
        self.title.setVisible(bool(title))
        self._lay.addWidget(self.title)

    def add(self, widget: QWidget) -> None:
        self._lay.addWidget(widget)
