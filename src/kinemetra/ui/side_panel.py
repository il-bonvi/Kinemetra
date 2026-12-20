"""Pannello laterale dell'editor: mostra lo strumento scelto; si apre e si chiude con una breve animazione
e si ridimensiona trascinando il bordo. Chiuso, il video prende tutto lo spazio."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal
from PySide6.QtWidgets import QFrame, QLabel, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from kinemetra.ui.theme import motion

_FREE = 16777215          # QWIDGETSIZE_MAX
_MIN, _DEFAULT = 280, 340


class SidePanel(QFrame):
    currentChanged = Signal(int)              # strumento mostrato; -1 = chiuso

    def __init__(self, splitter: QSplitter, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SidePanel")
        self._splitter = splitter
        self._index = -1
        self._pref = _DEFAULT
        self._w = 0
        self._anim = None
        self.title = QLabel()
        self.title.setObjectName("PanelTitle")
        self.stack = QStackedWidget()
        self._titles: list[str] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 10, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(self.title)
        lay.addWidget(self.stack, 1)
        self.hide()

    def add(self, widget: QWidget, title: str) -> int:
        self._titles.append(title)
        return self.stack.addWidget(widget)

    def index(self) -> int:
        return self._index

    def open(self, i: int) -> None:
        if i == self._index:
            return
        was_closed = self._index < 0
        self._index = i
        self.stack.setCurrentIndex(i)
        self.title.setText(self._titles[i])
        if was_closed:
            self.show()
            self._anim = motion.animate(self, b"reveal", 0, self._pref, finished=self._opened)
        self.currentChanged.emit(i)

    def close(self) -> None:
        if self._index < 0:
            return
        self._index = -1
        self._pref = max(_MIN, self.width()) if self.width() > 0 else self._pref
        self._anim = motion.animate(self, b"reveal", self._w, 0, finished=self.hide)
        self.currentChanged.emit(-1)

    def _opened(self) -> None:
        if self._index < 0:
            return
        self.setMinimumWidth(_MIN)
        self.setMaximumWidth(_FREE)
        total = sum(self._splitter.sizes()) or self._splitter.width()
        self._splitter.setSizes([max(200, total - self._pref), self._pref])

    def _get_reveal(self) -> int:
        return self._w

    def _set_reveal(self, w: int) -> None:
        self._w = int(w)
        self.setMinimumWidth(self._w)
        self.setMaximumWidth(self._w)

    reveal = Property(int, _get_reveal, _set_reveal)
